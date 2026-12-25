"""Import the published Square-1 CO, EO, CP and EP sets from SpeedCubeDB."""
import argparse
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

from sq1_engine import apply, format_moves, parse, step
from stages import VANDENBERGH_STAGES, stage_ready, stage_solved
from storage import DATA, atomic_json

SOURCE = "https://speedcubedb.com/a/SQ1"


def import_stage(stage, html):
    category = "SQ1" + stage.upper()
    source = SOURCE + "/" + category
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select(".singlealgorithm[data-alg]")
    if not rows or any(row.select_one(f'[data-category="{category}"]') is None for row in rows):
        raise ValueError(f"{stage}: this is not the expected SpeedCubeDB category")
    cases = []
    for row in rows:
        name = row["data-alg"].strip()
        setup = parse(row.select_one(".setup-case a").get_text(strip=True), bare=True)
        state = apply(setup)
        step(state, None)
        if not stage_ready(stage, state) or stage_solved(stage, state):
            raise ValueError(f"{stage}/{name}: the published setup is not an unsolved case for this stage")
        published = [item.get_text(strip=True) for item in row.select(".formatted-alg")]
        working = []
        for text in published:
            try:
                solution = parse(text, bare=True)
                if stage_solved(stage, apply(solution, state)):
                    working.append(solution)
            except ValueError:
                continue
        if not working:
            raise ValueError(f"{stage}/{name}: no published algorithm solves the setup")
        moves = working[0]
        cases.append({
            "id": stage + "-scdb-" + row.select_one("[data-algid]")["data-algid"],
            "name": name, "min_slices": moves.count(None), "base_setup": format_moves(setup),
            "solution": format_moves(moves), "source": source,
            "source_algorithms": published, "verified": True,
        })
    if len({case["id"] for case in cases}) != len(rows):
        raise ValueError(f"{stage}: duplicate IDs")
    cases.sort(key=lambda case: (case["min_slices"], case["name"]))
    return {"version": 1, "source": source, "cases": cases,
            "report": {"cards": len(rows),
                       "groups": dict(Counter(case["min_slices"] for case in cases)),
                       "source_algorithms": sum(len(case["source_algorithms"]) for case in cases)}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html_directory", type=Path)
    options = cli.parse_args()
    databases = {stage: import_stage(stage, (options.html_directory / f"{stage}.html").read_bytes())
                 for stage in VANDENBERGH_STAGES}
    for stage, database in databases.items():
        atomic_json(DATA / stage / "algorithms.json", database)
        print(stage.upper(), database["report"])


if __name__ == "__main__":
    main()
