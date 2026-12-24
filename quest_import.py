"""Extract case data from locally saved SpeedCube Quest pages."""
import json
import re
import sys
from pathlib import Path


def loader(path):
    source = path.read_text(encoding="utf-8")
    if path.suffix == ".data":
        values = json.loads(source.splitlines()[0])
    else:
        payload = re.search(r'\.enqueue\((".*?")\);', source)[1]
        values = json.loads(json.loads(payload))

    def decode(index):
        if index < 0:
            return None
        value = values[index]
        if isinstance(value, dict):
            return {values[int(key[1:])]: decode(ref) for key, ref in value.items()}
        if isinstance(value, list):
            return [decode(ref) for ref in value]
        return value

    data = decode(0)
    if path.suffix == ".data":
        return next(v["data"] for v in data.values() if "wire" in v.get("data", {}))
    return next(v for key, v in data["loaderData"].items() if key != "root")


def extract(directory):
    result = {}
    for path in sorted(directory.glob("*-*.html")):
        if not path.name.startswith(("2x2-", "3x3-", "megaminx-", "pyraminx-")):
            continue
        event, slug = path.stem.split("-", 1)
        wire = loader(path)["wire"]
        rows = wire["overview"]
        groups = {case_id: name for name, ids in (wire["pickerGroups"] or {}).items() for case_id in ids}
        if slug == "zbll":
            rows = []
            for case in wire["cases"]:
                detail_path = directory / "zbll" / (case["slug"] + ".data")
                detail = loader(detail_path)["wire"]
                rows.append({**detail["selected"], "top": detail["rows"]})
        for case in rows:
            relative = case.get("source") or f"{event}/{slug}"
            extra = directory / (f"{relative}/{case['slug']}".replace("/", "_") + ".data")
            if extra.exists():
                case["top"] = loader(extra)["wire"]["rows"]
        result[path.stem] = [
            {"id": c["anchor"], "name": c["name"], "group": groups.get(c["caseId"]) or c.get("subgroup") or None,
             "setup": c.get("setup"), "options": [
                 {"alg": a["alg"], "auf": a.get("auf") or ""} for a in c.get("top", [])],
             "source": f"https://speedcube.quest/algorithms/{c.get('source') or f'{event}/{slug}'}/{c['slug']}"}
            for c in rows
        ]
    if "pyraminx-l4e" in result:
        l3e = []
        for case in result["pyraminx-l4e"]:
            if case["group"] != "Upper-Edge Solved":
                continue
            slug = case["id"].removeprefix("l4e-")
            page = directory / "pyraminx-l3e" / f"{slug}.data"
            options = case["options"]
            if page.exists():
                options = [{"alg": row["alg"], "auf": row.get("auf") or ""}
                           for row in loader(page)["wire"]["rows"]]
            l3e.append({**case, "id": f"l3e-{slug}", "group": None, "options": options})
        result["pyraminx-l3e"] = l3e
    return result


if __name__ == "__main__":
    print(json.dumps(extract(Path(sys.argv[1])), ensure_ascii=True))
