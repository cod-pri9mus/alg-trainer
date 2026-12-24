"""Extract FTO case names, setups and move sequences from saved source pages."""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup


def load(directory):
    results = {}
    for key, path in (("1l3t", "fto-1l3t"), ("2l3t", "fto-2-look-l3t"), ("3l3t", "fto-3-look-l3t")):
        page = BeautifulSoup((directory / f"fto-{key}.html").read_bytes(), "html.parser")
        cases = json.loads(page.select_one("#lx-data").string)["cases"]
        results[key] = [
            {"id": case["id"], "name": case["label"], "group": case["group"],
             "setup": case.get("su"), "options": case["a"],
             "source": f"https://hcubist.com/learn/algorithms/{path}/#{case['id']}"}
            for case in cases
        ]
    source = "https://zwegner.github.io/cubing/fto/lbt-algs.html"
    page = BeautifulSoup((directory / "fto-lbt.html").read_bytes(), "html.parser")
    extra_source = "https://cubemuch.com/en/algs/fto/lbt/"
    extra = json.loads((directory / "fto-lbt-cm.json").read_bytes())["cases"]
    first = next(case for case in extra if case["t"] == "IS1")
    results["lbt"] = []
    for label in page.select(".case-label"):
        cell = label.parent
        name = list(label.stripped_strings)[0]
        current = cell.find_previous("td", class_="big-header")
        for duplicate in cell.select(".flip"):
            duplicate.decompose()
        options = [a.get_text(" ", strip=True) for a in cell.select(".alg-text")]
        generated = cell.select_one(".gen")
        if generated:
            options.extend(re.sub(r"\s*\(\d+\)$", "", line.strip())
                           for line in generated.get_text(" ", strip=False).splitlines() if line.strip())
        if name == "Case 1":
            # The original sheet leaves the first case without an algorithm.
            options = [row[0] for row in first["x"]]
        if options:
            results["lbt"].append({"id": name.lower().replace(" ", "-"), "name": name,
                                   "group": current.get_text(" ", strip=True),
                                   "options": options,
                                   "source": extra_source if name == "Case 1" else f"{source}#{current['id']}"})
    return results


if __name__ == "__main__":
    print(json.dumps(load(Path(sys.argv[1])), ensure_ascii=True))
