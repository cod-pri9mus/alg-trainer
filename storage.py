"""Versioned JSON with atomic writes, recovery backups and a roll-forward journal."""
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4
from cube import OLL_GROUPS

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DEFAULT_SESSION = {"id": "default", "name": "Основная"}
TRAINING_MODES = ("shuffle", "random", "weak")
DEFAULTS = {
    "settings": {"selected": None, "mode": "shuffle", "active_session": "default",
                 "hold_ms": 300, "hidden": [], "expanded": [1], "final_turn": False,
                 "cube_palette": ["U", "F"], "cube_slot": "FR",
                 "panels": {"cases": True, "history": True},
                 "graph": {"session": "current", "days": 0, "case": "", "slices": 0,
                           "mean": True, "ao5": True, "ao12": False}},
    "history": [],
    "sessions": [DEFAULT_SESSION],
}


def read_json(path):
    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(dir=path.parent, suffix=".pending")
    temporary = Path(filename)
    try:
        with os.fdopen(fd, "w", encoding="utf8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def now():
    return datetime.now(timezone.utc).isoformat()


def unpack(value, name):
    if isinstance(value, dict) and "version" in value:
        if value["version"] != 1:
            raise RuntimeError(f"Неподдерживаемая версия {name}")
        payload = value.get("data")
    else:
        payload = value  # Unversioned history and settings from earlier builds.
    if not isinstance(payload, type(DEFAULTS[name])):
        raise ValueError(f"Неправильная структура {name}")
    if name == "settings":
        validate_saved_settings(payload)
    if name == "history":
        for item in payload:
            if (not isinstance(item, dict) or not {"id", "session_id", "case_id", "ms", "date"} <= item.keys()
                    or type(item["ms"]) is not int or item["ms"] < 0):
                raise ValueError("Некорректная запись истории")
            datetime.fromisoformat(item["date"])
    if name == "sessions" and (not payload or any(
            not isinstance(item, dict) or not isinstance(item.get("id"), str)
            or not isinstance(item.get("name"), str) for item in payload)):
        raise ValueError("Некорректный список сессий")
    return payload


def validate_saved_settings(payload):
    # Accept missing fields from previous schemas. Reject malformed values before use.
    for key, default in DEFAULTS["settings"].items():
        if key not in payload or key == "selected":
            continue
        if type(payload[key]) is not type(default):
            raise ValueError(f"Некорректная настройка {key}")
    selected = payload.get("selected")
    if selected is not None and (not isinstance(selected, list)
                                 or any(not isinstance(item, str) for item in selected)):
        raise ValueError("Некорректный выбор ситуаций")
    if payload.get("mode", "shuffle") not in TRAINING_MODES:
        raise ValueError("Некорректный режим")
    if not 100 <= payload.get("hold_ms", 300) <= 1500:
        raise ValueError("Некорректное удержание Space")
    if any(item not in ("name", "slices", "shape", "solution") for item in payload.get("hidden", [])):
        raise ValueError("Некорректные настройки видимости")
    if any(not ((type(item) is int and item > 0) or item in (*OLL_GROUPS, "L2E", "L3E", "L4E", "L2C", "Half Centers"))
           for item in payload.get("expanded", [])):
        raise ValueError("Некорректные категории")
    for key in ("panels", "graph"):
        defaults = DEFAULTS["settings"][key]
        for field, value in payload.get(key, {}).items():
            if field in defaults and type(value) is not type(defaults[field]):
                raise ValueError(f"Некорректная настройка {key}.{field}")


class Storage:
    def __init__(self, root=DATA):
        self.root = Path(root)
        self.lock = RLock()
        self.journal = self.root / "transaction.pending"
        self.warnings = []
        self.read_only = set()
        self.recover()
        self.data = {name: self.load(name) for name in DEFAULTS}

    def path(self, name):
        return self.root / (name + ".json")

    def load(self, name):
        path = self.path(name)
        if not path.exists():
            atomic_json(path, {"version": 1, "data": DEFAULTS[name]})
        try:
            return unpack(read_json(path), name)
        except (ValueError, OSError):
            damaged = self.root / "backups" / f"{name}.damaged-{uuid4().hex}.json"
            damaged.parent.mkdir(parents=True, exist_ok=True)
            damaged.write_bytes(path.read_bytes())
            backup = self.root / "backups" / path.name
            try:
                valid = unpack(read_json(backup), name)
                atomic_json(path, {"version": 1, "data": valid})
                self.warnings.append(f"{name}: восстановлено из резервной копии.")
                return valid
            except (ValueError, OSError):
                self.warnings.append(f"{name}: повреждённый файл сохранён в backups.")
                if name != "settings":
                    self.read_only.add(name)
                    self.warnings.append(f"{name}: запись заблокирована до восстановления файла.")
                    return DEFAULTS[name]
                atomic_json(path, {"version": 1, "data": DEFAULTS[name]})
                return DEFAULTS[name]

    def recover(self):
        if not self.journal.exists():
            return None
        changes = read_json(self.journal)
        for name, value in changes.items():
            unpack({"version": 1, "data": value}, name)
            atomic_json(self.path(name), {"version": 1, "data": value})
        self.journal.unlink()
        return changes

    def sync(self):
        recovered = self.recover()
        if recovered:
            self.data.update(recovered)

    def commit(self, **changes):
        with self.lock:
            self.sync()
            if changes.keys() & self.read_only:
                raise OSError("Сначала восстановите повреждённые файлы.")
            for name, value in changes.items():
                unpack({"version": 1, "data": value}, name)
                atomic_json(self.root / "backups" / self.path(name).name,
                            {"version": 1, "data": self.data[name]})
            if len(changes) == 1:
                name, value = next(iter(changes.items()))
                atomic_json(self.path(name), {"version": 1, "data": value})
                self.data.update(changes)
            else:
                atomic_json(self.journal, changes)
                self.sync()
