"""Local Flask server and Windows launcher."""
import argparse
import hmac
import logging
import secrets
import subprocess
import time
import webbrowser
from logging.handlers import RotatingFileHandler
from threading import Thread
from uuid import UUID, uuid4

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from cube import apply_cube, inverse_tokens, moves, solved
from cube_catalog import CUBE_SETS, NON_CUBES, SLOTS, valid_palette
from werkzeug.serving import make_server

from shape_solver import distances, key
from obl import OblScrambles, colored_snapshot, oriented, pattern
from sq1_engine import SOLVED, apply, is_cube_shape, parse
from stages import STAGES, PblScrambles, PermutationScrambles, stage_ready, stage_solved
from statistics_service import filtered, progress, series, summary
from storage import DATA, DEFAULTS, ROOT, TRAINING_MODES, Storage, atomic_json, now, read_json
from training import Queue


TRAINERS = {"cs": ("Cubeshape", "/"), "obl": ("OBL", "/obl/"),
            **{stage: (stage.upper(), f"/{stage}/") for stage in STAGES}}
CUBE_TRAINERS = {key: (discipline, label) for discipline, entries in CUBE_SETS.items() for key, label in entries}
DISCIPLINES = {"sq1": ("Square-1", "/"),
               **{label: (NON_CUBES.get(label, label.replace("x", "×")), f"/{entries[0][0]}/")
                  for label, entries in CUBE_SETS.items()}}


def verified_cases(root, *, obl=False, stage=None, cube=False):
    path = root / "algorithms.json"
    if not path.exists():
        return []
    database = read_json(path)
    if database.get("version") != 1:
        raise ValueError("Неизвестная версия базы алгоритмов")
    if cube:
        cases = database["cases"]
        if not cases or len({case["id"] for case in cases}) != len(cases):
            raise ValueError("Некорректная база кубика")
        for case in cases:
            if "setup" in case:
                if not case.get("setup") or not case.get("solution") or not (case.get("size") or case.get("shape")):
                    raise ValueError(f"Неполная карточка {case['id']}")
                continue
            seq, size = moves(case["solution"]), case["size"]
            state = apply_cube(size, inverse_tokens(seq))
            if state == solved(size) or apply_cube(size, seq, state) != solved(size):
                raise ValueError(f"Не прошла проверку карточка {case['id']}")
        return cases
    if stage:
        cases = database["cases"]
        if not cases or len({case["id"] for case in cases}) != len(cases):
            raise ValueError(f"Некорректная база {stage.upper()}")
        for case in cases:
            state = apply(parse(case["base_setup"]))
            if (not stage_ready(stage, state) or stage_solved(stage, state)
                    or not stage_solved(stage, apply(parse(case["solution"]), state))):
                raise ValueError(f"Не прошла проверку карточка {case['id']}")
        return cases
    if obl:
        cases = database["cases"]
        if len(cases) != 185 or len({case["id"] for case in cases}) != len(cases):
            raise ValueError("Неполная база OBL")
        for case in cases:
            state = apply(parse(case["base_setup"]))
            if (not is_cube_shape(state) or oriented(state)
                    or pattern(state) != case["obl_pattern"]
                    or not oriented(apply(parse(case["solution"]), state))):
                raise ValueError(f"Не прошла проверку карточка {case['id']}")
        return cases
    cache_path = root / "shape_distances.json"
    computed = {key(shape): depth for shape, depth in distances().items()}
    if not cache_path.exists() or read_json(cache_path) != {"version": 1, "distances": computed}:
        atomic_json(cache_path, {"version": 1, "distances": computed})
    seen = set()
    for case in database["cases"]:
        state = apply(parse(case["base_setup"]))
        if (case["id"] in seen or case["verified"] is not True
                or key(state.shape()) != case["signature"]
                or computed.get(case["signature"]) != case["min_slices"]
                or not 1 <= case["min_slices"] <= 7
                or [list(layer) for layer in state.orientation()] != case["orientation"]
                or not is_cube_shape(apply(parse(case["solution"]), state))):
            raise ValueError(f"Не прошла проверку карточка {case['id']}")
        seen.add(case["id"])
    return database["cases"]


def create_app(root=DATA, *, port=None, stop=None, obl=False, stage=None, cube_key=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    token = secrets.token_urlsafe(32)
    english = read_json(ROOT / "static" / "js" / "en.json")
    db, cases = Storage(root), verified_cases(root, obl=obl, stage=stage, cube=bool(cube_key))
    if cube_key:
        queue = Queue(cube=True)
    elif stage == "pbl":
        queue = Queue(scrambles=PblScrambles)
    elif stage in ("cp", "ep"):
        queue = Queue(scrambles=PermutationScrambles)
    else:
        queue = Queue(scrambles=OblScrambles) if obl or stage else Queue()
    database_path = root / "algorithms.json"
    report = read_json(database_path).get("report", {}) if database_path.exists() else {}
    catalog = {key: report[key] for key in ("cards", "source_algorithms") if key in report}
    if "label" in report:
        catalog["label"] = report["label"]
    if obl:
        catalog["label"] = "SQ1 OBL"
        catalog["solved_shape"] = colored_snapshot(SOLVED)
    discipline = CUBE_TRAINERS[cube_key][0] if cube_key else "sq1"
    trainers = ({key: (label, f"/{key}/") for key, label in CUBE_SETS[discipline]}
                if cube_key else TRAINERS)
    case_ids = {case["id"] for case in cases}
    case_groups = {case.get("group") for case in cases}
    maximum_slices = max(7, max((case["min_slices"] for case in cases), default=0))
    slice_filters = {str(i) for i in range(maximum_slices + 1)}
    lease = None

    def ui_language():
        return "en" if request.cookies.get("sq1_language") == "en" else "ru"

    def translate(message):
        if ui_language() == "ru":
            return message
        prefix = "Некорректная настройка "
        if message.startswith(prefix):
            return english[prefix.strip()] + " " + message[len(prefix):]
        return english.get(message, message)

    def error(message, status=400):
        details = {"error": translate(message)}
        if message == "Тренировка активна в другой вкладке":
            details["code"] = "tab_conflict"
        return jsonify(details), status

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return error(exc.description, exc.code)

    @app.errorhandler(OSError)
    def storage_error(exc):
        app.logger.exception("Ошибка локальных данных")
        return error("Ошибка записи. Повторите действие после проверки файлов данных.", 503)

    @app.before_request
    def guard():
        allowed = {f"127.0.0.1:{port}"} if port is not None else {"localhost"}
        if request.host not in allowed:
            return error("Недопустимый Host", 403)
        if request.method not in ("GET", "HEAD"):
            if (request.headers.get("Origin") != f"http://{request.host}"
                    or not hmac.compare_digest(request.headers.get("X-Local-Token", ""), token)):
                return error("Недопустимый источник запроса", 403)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'")
        return response

    def settings():
        defaults = DEFAULTS["settings"]
        saved = db.data["settings"]
        result = {**defaults, **{k: v for k, v in saved.items()
                               if k in defaults and (k == "selected" or type(v) is type(defaults[k]))}}
        for key in ("panels", "graph"):
            result[key] = {**defaults[key], **result[key]}
        if result["selected"] is not None:
            result["selected"] = [x for x in result["selected"] if x in case_ids]
        if result["active_session"] not in {s["id"] for s in db.data["sessions"]}:
            result["active_session"] = db.data["sessions"][0]["id"]
        if not valid_palette(result["cube_palette"]):
            result["cube_palette"] = defaults["cube_palette"]
        if result["cube_slot"] not in SLOTS:
            result["cube_slot"] = defaults["cube_slot"]
        return result

    def body():
        payload = request.get_json(silent=True)
        return payload if isinstance(payload, dict) else {}

    def active_tab():
        return lease is not None and request.headers.get("X-Training-Tab") == lease

    def next_case():
        current = settings()
        history = filtered(db.data["history"], current["active_session"])
        return queue.next(cases, current, history)

    def training_data():
        history = filtered(db.data["history"], settings()["active_session"])
        return {"attempts": history[-100:][::-1],
                "stats": summary([a["ms"] for a in history])}

    @app.get("/")
    def index():
        lang = ui_language()
        return render_template("index.html", token=token, lang=lang, t=translate, obl=obl,
                               api_base=request.script_root, trainers=trainers,
                               disciplines=DISCIPLINES, discipline=discipline, cube_key=cube_key,
                               cube_palette_picker=bool(cube_key and discipline not in NON_CUBES),
                               active_trainer=cube_key or stage or ("obl" if obl else "cs"),
                               messages=english if lang == "en" else {})

    @app.get("/api/health")
    def health():
        return {"status": "ok", "app": "sq1-cubeshape-trainer"}

    @app.get("/api/bootstrap")
    def bootstrap():
        with db.lock:
            db.sync()
            return {"cases": cases, "catalog": catalog, "sessions": db.data["sessions"],
                    "settings": settings(), "warnings": db.warnings, **training_data()}

    @app.get("/api/cases")
    def get_cases():
        return {"cases": cases}

    @app.route("/api/settings", methods=["GET", "PUT"])
    def update_settings():
        with db.lock:
            db.sync()
            current = settings()
            if request.method == "GET":
                return current
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            changes = request.get_json(silent=True)
            if not isinstance(changes, dict):
                return error("Ожидался объект настроек JSON")
            for k, v in changes.items():
                valid = (
                    (k == "selected" and (v is None or isinstance(v, list) and
                                          all(isinstance(i, str) and i in case_ids for i in v)))
                    or (k == "mode" and v in TRAINING_MODES)
                    or (k == "active_session" and v in [s["id"] for s in db.data["sessions"]])
                    or (k == "hold_ms" and type(v) is int and 100 <= v <= 1500)
                    or (k == "final_turn" and type(v) is bool)
                    or (k == "cube_palette" and cube_key and valid_palette(v))
                    or (k == "cube_slot" and cube_key == "3-f2l" and v in SLOTS)
                    or (k == "hidden" and isinstance(v, list) and
                        all(i in ("name", "shape", "slices", "solution") for i in v))
                    or (k == "expanded" and isinstance(v, list) and
                        all((type(i) is int and i > 0) or
                            (isinstance(i, str) and i in case_groups) for i in v))
                    or (k == "panels" and isinstance(v, dict) and set(v) == {"cases", "history"}
                        and all(type(i) is bool for i in v.values()))
                    or (k == "graph" and isinstance(v, dict) and
                        set(v) == set(DEFAULTS["settings"]["graph"]) and
                        all(type(v[i]) is type(x) for i, x in DEFAULTS["settings"]["graph"].items())
                        and v["days"] in (0, 7, 30) and 0 <= v["slices"] <= maximum_slices
                        and v["session"] in ["current", "all", *[s["id"] for s in db.data["sessions"]]]
                        and (not v["case"] or v["case"] in case_ids))
                )
                if not valid:
                    return error(f"Некорректная настройка {k}")
            db.commit(settings={**current, **changes})
            return settings()

    @app.post("/api/training/claim")
    def claim():
        nonlocal lease
        tab = request.headers.get("X-Training-Tab", "")
        try:
            UUID(tab)
        except ValueError:
            return error("Некорректный идентификатор вкладки")
        with db.lock:
            if lease is not None and lease != tab and body().get("takeover") is not True:
                return error("Тренировка активна в другой вкладке", 409)
            lease = tab
            return {"ok": True}

    @app.post("/api/training/release")
    def release():
        nonlocal lease
        with db.lock:
            if active_tab():
                lease = None
        return {"ok": True}

    @app.post("/api/training/next")
    @app.post("/api/training/skip")
    def training():
        with db.lock:
            db.sync()
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            if request.path.endswith("/skip"):
                if queue.current and body().get("task") != queue.current["id"]:
                    return error("Скрамбл уже изменился", 409)
                queue.advance(skipped=True)
            if body().get("refresh") is True and queue.current is not None:
                current = settings()
                selected = current["selected"]
                ids = tuple(c["id"] for c in cases if selected is None or c["id"] in selected)
                if queue.configuration(ids, current) != queue.config:
                    queue.current = None
            return {"current": next_case()}

    @app.route("/api/attempts", methods=["GET", "POST"])
    def attempts():
        with db.lock:
            db.sync()
            if request.method == "GET":
                return training_data()
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            payload = body()
            attempt_id, duration = payload.get("id"), payload.get("ms")
            try:
                if not isinstance(attempt_id, str) or str(UUID(attempt_id)) != attempt_id:
                    raise ValueError
            except ValueError:
                return error("Некорректный ID попытки")
            if type(duration) is not int or not 0 <= duration <= 86_400_000:
                return error("Некорректное время")
            previous = next((a for a in db.data["history"] if a["id"] == attempt_id), None)
            if previous is not None:
                if previous.get("task_id") != payload.get("task") or previous["ms"] != duration:
                    return error("ID попытки уже использован", 409)
                if queue.current and queue.current["id"] == previous["task_id"]:
                    queue.advance()
                return {"current": next_case(), **training_data()}
            current = queue.current
            if current is None or current["id"] != payload.get("task"):
                return error("Скрамбл уже изменился", 409)
            record = {k: v for k, v in current.items() if k not in {"id", "progress", "pool_count"}}
            record.update(id=attempt_id, task_id=current["id"], ms=duration, date=now())
            db.commit(history=[*db.data["history"], record])
            queue.advance()
            return {"current": next_case(), **training_data()}

    @app.delete("/api/attempts/<attempt_id>")
    def delete_attempt(attempt_id):
        with db.lock:
            db.sync()
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            history = [a for a in db.data["history"] if a["id"] != attempt_id]
            if len(history) == len(db.data["history"]):
                return error("Попытка не найдена", 404)
            db.commit(history=history)
            return training_data()

    @app.route("/api/sessions", methods=["GET", "POST"])
    @app.route("/api/sessions/<sid>", methods=["PATCH", "DELETE"])
    @app.delete("/api/sessions/<sid>/history")
    def sessions(sid=None):
        with db.lock:
            db.sync()
            stored = db.data["sessions"]
            if request.method == "GET":
                return {"sessions": stored}
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            current = settings()
            if sid is not None and sid not in {s["id"] for s in stored}:
                return error("Сессия не найдена", 404)
            if request.method in ("POST", "PATCH"):
                name = body().get("name")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
                    return error("Название должно содержать от 1 до 80 символов")
                if request.method == "POST":
                    sid = str(uuid4())
                    stored = [*stored, {"id": sid, "name": name.strip()}]
                    current["active_session"] = sid
                else:
                    stored = [{**s, "name": name.strip()} if s["id"] == sid else s for s in stored]
                db.commit(sessions=stored, settings=current)
            else:
                history = [a for a in db.data["history"] if a["session_id"] != sid]
                if request.path.endswith("/history"):
                    db.commit(history=history)
                else:
                    if len(stored) == 1:
                        return error("Должна остаться хотя бы одна сессия", 409)
                    stored = [s for s in stored if s["id"] != sid]
                    if current["active_session"] == sid:
                        current["active_session"] = stored[0]["id"]
                    db.commit(sessions=stored, settings=current, history=history)
            return {"sessions": stored, "settings": settings(), **training_data()}

    @app.get("/api/statistics")
    def statistics():
        with db.lock:
            db.sync()
            session = request.args.get("session", "current")
            if session == "current":
                session = settings()["active_session"]
            if session != "all" and session not in {s["id"] for s in db.data["sessions"]}:
                return error("Сессия не найдена", 404)
            days = request.args.get("days", "0")
            slices = request.args.get("slices", "0")
            if days not in {"0", "7", "30"} or slices not in slice_filters:
                return error("Некорректный период или категория")
            case_id = request.args.get("case", "")
            records = filtered(db.data["history"], session, int(days), case_id, int(slices))
            roster = [c for c in cases if (not case_id or c["id"] == case_id)
                      and (slices == "0" or c["min_slices"] == int(slices))]
            rows, categories = progress(roster, records)
            return {"summary": summary([a["ms"] for a in records]), "series": series(records),
                    "cases": rows, "categories": categories, "attempts": records}

    @app.post("/shutdown")
    def shutdown():
        with db.lock:
            if not active_tab():
                return error("Тренировка активна в другой вкладке", 409)
            db.sync()
            response = jsonify(stopped=True)
            if stop:
                response.call_on_close(lambda: Thread(target=stop, daemon=True).start())
            return response

    return app


def create_trainer(root=DATA, *, port=None, stop=None):
    cubeshape = create_app(root, port=port, stop=stop)
    obl = create_app(root / "obl", port=port, stop=stop, obl=True)
    stages = {f"/{stage}": create_app(root / stage, port=port, stop=stop, stage=stage)
              for stage in STAGES}
    cubes = {f"/{key}": create_app(root / key, port=port, stop=stop, cube_key=key)
             for key in CUBE_TRAINERS if (root / key / "algorithms.json").is_file()}
    return DispatcherMiddleware(cubeshape, {"/obl": obl, **stages, **cubes})


def existing_url(instance):
    from urllib.request import urlopen
    for _ in range(30):
        try:
            url = f"http://127.0.0.1:{int(read_json(instance)['port'])}"
            with urlopen(url + "/api/health", timeout=0.25) as response:
                if b"sq1-cubeshape-trainer" in response.read():
                    return url
        except (OSError, ValueError, KeyError):
            time.sleep(0.1)
    return None


def open_desktop_window(url):
    window = ROOT / "logs" / "desktop" / "AlgTrain.Window.exe"
    profile = ROOT / "logs" / "webview-profile"
    subprocess.run([str(window), url, str(profile)], check=True)


def serve_desktop_window(server, url):
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        open_desktop_window(url)
    finally:
        server.shutdown()
        thread.join()


def main():
    import msvcrt
    options = argparse.ArgumentParser()
    options.add_argument("--no-browser", action="store_true")
    options.add_argument("--obl", action="store_true")
    options.add_argument("--desktop", action="store_true")
    args = options.parse_args()
    path = "/obl/" if args.obl else "/"
    logs = ROOT / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[RotatingFileHandler(logs / "app.log", encoding="utf8",
                                                      maxBytes=500_000, backupCount=2)])
    instance = logs / "instance.json"
    with (logs / "instance.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            url = existing_url(instance)
            if not url:
                logging.error("Не удалось открыть уже работающий экземпляр")
            elif not args.no_browser and not args.desktop:
                webbrowser.open(url + path)
            return
        server = None
        try:
            # Bind first so the exact port is available for Host checks.
            server = make_server("127.0.0.1", 0, lambda *_: (), threaded=True)
            server.app = create_trainer(port=server.server_port, stop=server.shutdown)
            atomic_json(instance, {"port": server.server_port})
            url = f"http://127.0.0.1:{server.server_port}"
            logging.info("Сервер запущен: %s", url)
            if args.desktop and not args.no_browser:
                serve_desktop_window(server, url + path)
            else:
                if not args.no_browser:
                    Thread(target=webbrowser.open, args=(url + path,), daemon=True).start()
                server.serve_forever()
        except KeyboardInterrupt:
            logging.info("Остановлено с клавиатуры")
        except Exception:
            logging.exception("Не удалось запустить тренажёр")
            raise
        finally:
            if server:
                server.server_close()
            instance.unlink(missing_ok=True)
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == "__main__":
    main()
