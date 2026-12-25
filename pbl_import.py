"""Import the complete 967-case Square-1 PBL catalog from a saved HCubist page."""
import argparse
import json
from pathlib import Path

from bs4 import BeautifulSoup

from sq1_engine import SOLVED, apply, format_moves, inverse, parse, step
from stages import pbl_case_key, stage_ready, stage_solved
from storage import DATA, atomic_json

SOURCE = "https://hcubist.com/learn/algorithms/square1-pbl/"
PBL_COUNT = 967


def import_pbl(html):
    data = BeautifulSoup(html, "html.parser").select_one("#lx-data")
    if data is None:
        raise ValueError("Missing HCubist catalog")
    rows = json.loads(data.get_text())["cases"]
    cases, keys, ids = [], set(), set()
    for row in rows:
        case_id = "pbl-" + row["id"]
        if row["kind"] != "s1b" or case_id in ids or not row["a"]:
            raise ValueError(f"{case_id}: invalid PBL row")
        solution = parse(row["a"][0], bare=True)
        setup = inverse(solution)
        position = apply(setup)
        step(position, None)
        key = pbl_case_key(position)
        if (not stage_ready("pbl", position) or stage_solved("pbl", position)
                or apply(solution, position) != SOLVED or key in keys):
            raise ValueError(f"{case_id}: invalid or duplicate PBL position")
        ids.add(case_id)
        keys.add(key)
        cases.append({
            "id": case_id, "name": row["label"], "group": row["group"].removeprefix("PBL: "),
            "base_setup": format_moves(setup), "solution": format_moves(solution),
            "min_slices": solution.count(None), "source": SOURCE, "verified": True,
        })
    if len(cases) != PBL_COUNT:
        raise ValueError(f"Expected {PBL_COUNT} PBL cases, found {len(cases)}")
    return {"version": 1, "source": SOURCE, "cases": cases,
            "report": {"label": "HCubist PBL", "cards": len(cases), "source_algorithms": len(cases)}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html", type=Path)
    options = cli.parse_args()
    database = import_pbl(options.html.read_bytes())
    atomic_json(DATA / "pbl" / "algorithms.json", database)
    print(database["report"])
