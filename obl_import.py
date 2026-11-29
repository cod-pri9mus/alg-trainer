"""Build the OBL database from the SQ1 OBL index and saved case pages."""
import argparse
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

from obl import SOURCE, pattern, setup_options
from sq1_engine import format_moves, parse
from storage import DATA, atomic_json


def load_index(path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    rows = []
    for link in soup.select('td.caseName > a[href^="/learn/cases/"]'):
        slug = link["href"].rsplit("/", 1)[1]
        slices = int(link.find_parent("tr").select_one("td.caseOptimalColumn").get_text(strip=True))
        rows.append((slug, link.get_text(" ", strip=True), slices))
    if len(rows) != 185 or len({row[0] for row in rows}) != len(rows):
        raise ValueError(f"Expected 185 distinct training links, found {len(rows)}")
    return rows


def published_algorithms(soup):
    choices = []
    for heading in soup.select("h3"):
        label = heading.get_text(" ", strip=True)
        if label.startswith("Best Alg:"):
            choices.append(("best", label.split(":", 1)[1].strip()))
        elif label in ("Other Algs", "Color Mirror Algs"):
            section = "alternate" if label == "Other Algs" else "color_mirror"
            choices.extend((section, item.get_text(" ", strip=True))
                           for item in heading.parent.select("li b"))
    return choices


def make_database(index, pages):
    cases, failures = [], []
    for slug, name, slices in load_index(index):
        soup = BeautifulSoup((pages / (slug + ".html")).read_bytes(), "html.parser")
        title = soup.select_one("h1#main")
        if title is None or title.get_text(" ", strip=True) != name:
            raise ValueError(f"Page title differs for {slug}")
        published = published_algorithms(soup)
        for kind, text in published:
            try:
                solution = parse(text, bare=True)
            except ValueError:
                continue
            options = list(setup_options(solution))
            if options:
                break
        else:
            failures.append((slug, name, published[:1]))
            continue
        setup, state = options[0]
        cases.append({
            "id": "obl-" + slug, "name": name, "min_slices": slices,
            "solution_slices": solution.count(None),
            "solution": format_moves(solution), "base_setup": format_moves(setup),
            "orientation": state.orientation(), "obl_pattern": pattern(state),
            "source": SOURCE + "/" + slug, "source_kind": kind, "source_notation": text,
            "source_algorithms": [{"kind": category, "notation": notation}
                                  for category, notation in published],
            "verified": True,
        })
    if failures:
        raise ValueError(f"Cases without a legal published algorithm: {failures}")
    patterns = Counter(case["obl_pattern"] for case in cases)
    duplicates = {key: [case["name"] for case in cases if case["obl_pattern"] == key]
                  for key, count in patterns.items() if count > 1}
    if duplicates:
        raise ValueError(f"OBL patterns are duplicated: {duplicates}")
    return {"version": 1, "source": SOURCE, "cases": cases,
            "report": {"cards": len(cases), "patterns": len(patterns),
                       "source_algorithms": sum(len(case["source_algorithms"]) for case in cases)}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("index", type=Path)
    cli.add_argument("pages", type=Path)
    args = cli.parse_args()
    database = make_database(args.index, args.pages)
    atomic_json(DATA / "obl" / "algorithms.json", database)
    print(database["report"])


if __name__ == "__main__":
    main()
