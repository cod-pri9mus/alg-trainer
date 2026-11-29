"""Import public SpeedCubeDB HTML without changing the user's training data."""
import argparse
import sys
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

from sq1_engine import State, apply, format_moves, inverse, is_cube_shape, normalize, parse, rotate, signature, step
from shape_solver import distances, key
from storage import DATA, atomic_json

SOURCE = "https://speedcubedb.com/a/SQ1/SQ1CS"
INVERT_SETUP_CASES = frozenset({
    "scdb-10614", "scdb-10615", "scdb-10616", "scdb-10617",
    "scdb-10689", "scdb-10754", "scdb-10755",
})


def diagram_layer(value):
    if not value or set(value.lower()) - {"e", "c"}:
        raise ValueError("Неизвестное кодирование диаграммы")
    units = tuple(i for i, piece in enumerate(reversed(value.lower()))
                  for _ in range(1 if piece == "e" else 2))
    if len(units) != 12:
        raise ValueError("Некорректная ширина слоя на диаграмме")
    return rotate(units, 6)


def source_card(row):
    setup = row.select_one(".setup-case a")
    return {
        "id": "scdb-" + row.select_one("[data-algid]")["data-algid"],
        "name": row["data-alg"].strip(),
        "source_category": row.get("data-subgroup"),
        "source": quote(urljoin(SOURCE + "/", "/" + row.select_one("h2 a")["href"].lstrip("/")), safe=":/_"),
        "setup": setup.get_text(strip=True) if setup else None,
        "algorithms": [
            {"source_order": index, "notation": notation, "status": "unchecked"}
            for index, alternative in enumerate(row.select(".formatted-alg"), 1)
            if (notation := alternative.get_text(strip=True))
        ],
    }


def solves(moves, state):
    try:
        return is_cube_shape(apply(moves, state))
    except ValueError:
        return False


def inspect_algorithm(entry, state):
    try:
        moves = parse(entry["notation"], bare=True)
    except ValueError:
        entry.update(status="invalid", reason="invalid_notation")
        return
    try:
        solved = is_cube_shape(apply(moves, state))
    except ValueError:
        solved = False
        reason = "illegal_slice"
    else:
        reason = "non_cube_result"
    if solved:
        entry.update(status="verified", algorithm=format_moves(moves))
        return

    shifts = (
        tuple(map(normalize, pair))
        for pair in product(range(12), repeat=2)
        if pair != (0, 0)
    )
    valid = [shift for shift in shifts if solves(moves, step(state, shift))]
    if valid:
        shift = min(valid, key=lambda pair: (sum(map(abs, pair)), pair))
        entry.update(status="verified_with_rotation", algorithm=format_moves(moves),
                     rotation=list(shift), reason=reason)
    else:
        entry.update(status="invalid", reason=reason)


def case_from_row(row, card=None):
    if card is None:
        card = source_card(row)
    name = card["name"]
    top_name, bottom_name = name.split(" / ", 1)
    image = row.select_one(".sqcube[data-t][data-b]")
    if image is None:
        raise ValueError("Нет независимой диаграммы")
    diagram = State(diagram_layer(image["data-t"]), diagram_layer(image["data-b"]))
    if is_cube_shape(diagram):
        return None
    if card["setup"] is None:
        raise ValueError("Нет опубликованного сетапа")
    setup = parse(card["setup"], bare=True)
    state = apply(setup)
    if state.orientation() != diagram.orientation():
        raise ValueError("Сетап не совпадает с ориентацией диаграммы")
    depth = distances().get(state.shape())
    if depth not in range(1, 8):
        raise ValueError("Форма вне проверенного графа")
    for entry in card["algorithms"]:
        inspect_algorithm(entry, state)
    primary = next((entry for entry in card["algorithms"] if entry["status"] == "verified"), None)
    if primary is None:
        if card["id"] not in INVERT_SETUP_CASES:
            raise ValueError("Ни один отображённый алгоритм не решает сетап")
        solution = inverse(setup)
        if not solves(solution, state):
            raise ValueError("Обратный сетап не восстанавливает кубическую форму")
    else:
        solution = parse(primary["algorithm"])
    return {
        "id": card["id"],
        "name": name, "top_name": top_name, "bottom_name": bottom_name,
        "min_slices": depth, "solution_slices": solution.count(None),
        "solution": format_moves(solution), "base_setup": format_moves(setup),
        "signature": key(state.shape()), "orientation": state.orientation(),
        "source_diagram": [image["data-t"], image["data-b"]],
        "mirror_key": key(tuple(signature(tuple(reversed(layer))) for layer in (state.top, state.bottom))),
        "source": card["source"],
        "source_order": primary["source_order"] if primary else None,
        "solution_origin": "published" if primary else "inverse_setup",
        "verified": True,
    }


def import_html(html):
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select(".singlealgorithm[data-subgroup][data-alg]")
    if not rows or any(row.select_one('[data-category="SQ1CS"]') is None for row in rows):
        raise ValueError("Не найдены карточки SQ1CS. Сохраните полную страницу в HTML.")
    cases, rejected, excluded, catalog = [], [], [], []
    for row in rows:
        name = row["data-alg"]
        try:
            card = source_card(row)
            catalog.append(card)
            record = case_from_row(row, card)
            if record is None:
                excluded.append(name)
                for entry in card["algorithms"]:
                    entry.update(status="excluded", reason="cube_shape")
            else:
                cases.append(record)
        except (ValueError, KeyError, AttributeError) as exc:
            rejected.append({"name": name, "reason": str(exc)})
    shape_counts = Counter(case["signature"] for case in cases)
    by_shape = {case["signature"]: case["id"] for case in cases if shape_counts[case["signature"]] == 1}
    if len(catalog) != len(rows) or len({card["id"] for card in catalog}) != len(catalog):
        raise ValueError("В базе найдены повторяющиеся ID")
    for case in cases:
        mirror = by_shape.get(case.pop("mirror_key"))
        case["mirror_id"] = mirror if mirror != case["id"] and case["signature"] in by_shape else None
    # The website can list several cards for the same geometric class.
    if (len(rows) < int(len(distances()) * 0.9) or "Square / Square" not in excluded
            or {case["min_slices"] for case in cases} != set(range(1, 8))):
        raise ValueError(f"Страница неполная или изменилась: {len(rows)} карточек")
    cases.sort(key=lambda case: (case["min_slices"], case["name"]))
    counts = Counter(entry["status"] for card in catalog for entry in card["algorithms"])
    return {
        "version": 1, "source": SOURCE, "cases": cases,
        "source_catalog": catalog,
        "report": {"html_sha256": sha256(html).hexdigest(), "cards": len(rows),
                   "imported": len(cases), "excluded": excluded,
                   "derived_from_setup": [case["name"] for case in cases
                                          if case["solution_origin"] == "inverse_setup"],
                   "source_algorithms": sum(counts.values()), "algorithm_statuses": dict(counts),
                   "categories": dict(Counter(case["min_slices"] for case in cases)),
                   "rejected": rejected},
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--html", type=Path)
    options = cli.parse_args()
    try:
        if options.html:
            html = options.html.read_bytes()
        else:
            response = requests.get(SOURCE, timeout=30)
            response.raise_for_status()
            html = response.content
        database = import_html(html)
        target = DATA / "algorithms.json"
        if target.exists():
            from storage import read_json
            previous = {case["id"] for case in read_json(target)["cases"]}
            if previous - {case["id"] for case in database["cases"]}:
                raise ValueError("Новый импорт теряет ранее проверенные случаи. База сохранена.")
        atomic_json(DATA / "shape_distances.json", {
            "version": 1, "distances": {key(shape): depth for shape, depth in distances().items()},
        })
        atomic_json(target, database)
        report = database["report"]
        print(f"Импортировано {report['imported']} из {report['cards']}. Категории: {report['categories']}")
        print(f"Алгоритмов в каталоге: {report['source_algorithms']}. Статусы: {report['algorithm_statuses']}")
        print(f"Решений из обратного сетапа: {len(report['derived_from_setup'])}")
        for item in report["rejected"]:
            print(f"{item['name']}: {item['reason']}")
    except (OSError, ValueError, requests.RequestException) as exc:
        print(f"Импорт остановлен: {exc}\nДля ручного импорта: python parser.py --html файл.html", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
