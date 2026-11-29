"""Statistics on chronological, filtered sequences in integer milliseconds."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean, median


def average(values):
    return mean(values) if values else None


def trimmed(values, size):
    if len(values) < size:
        return None
    return mean(sorted(values[-size:])[1:-1])


def summary(values, *, full=True):
    data = {"count": len(values), "last": values[-1] if values else None,
            "best": min(values, default=None), "worst": max(values, default=None),
            "mean": average(values)}
    for size in (5, 12):
        data[f"ao{size}"] = trimmed(values, size)
        if full:
            data[f"best_ao{size}"] = min(
                (trimmed(values[i-size:i], size) for i in range(size, len(values)+1)),
                default=None)
            data[f"mean{size}"] = average(values[-size:]) if len(values) >= size else None
    return data


def timestamp(value):
    result = datetime.fromisoformat(value)
    return result if result.tzinfo else result.replace(tzinfo=timezone.utc)


def filtered(history, session, days=0, case="", slices=0):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    return sorted((a for a in history if
                   (session == "all" or a["session_id"] == session)
                   and (not case or a["case_id"] == case)
                   and (not slices or a.get("min_slices") == slices)
                   and (cutoff is None or timestamp(a["date"]) >= cutoff)),
                  key=lambda a: timestamp(a["date"]))


def trend(values):
    if len(values) < 6:
        return None
    size = min(5, len(values)//2)
    previous = mean(values[-2*size:-size])
    return (mean(values[-size:]) - previous) / previous if previous else None


def progress(cases, attempts):
    groups = defaultdict(list)
    categories = defaultdict(list)
    for attempt in attempts:
        groups[attempt["case_id"]].append(attempt)
        categories[attempt.get("min_slices")].append(attempt)
    rows = []
    # Historical cases retain their labels after a base update.
    roster = {a["case_id"]: {"id": a["case_id"], "name": a.get("name", a["case_id"]),
                             "min_slices": a.get("min_slices")} for a in attempts}
    roster.update({c["id"]: c for c in cases})
    for case in roster.values():
        group = groups[case["id"]]
        values = [a["ms"] for a in group]
        rows.append({"id": case["id"], "name": case["name"], "min_slices": case["min_slices"],
                     **summary(values), "recent": average(values[-5:]), "trend": trend(values),
                     "date": group[-1]["date"] if group else None})
    baselines = {}
    maximum = max(7, max((row["min_slices"] or 0 for row in rows), default=0))
    depths = range(1, maximum + 1)
    for depth in depths:
        experienced = [r["recent"] for r in rows if r["min_slices"] == depth and r["count"] >= 3]
        if len(experienced) >= 2:
            baselines[depth] = median(experienced)
    for row in rows:
        baseline = baselines.get(row["min_slices"])
        row["relative"] = row["recent"] / baseline if row["count"] >= 3 and baseline else None
    buckets = []
    for depth in depths:
        values = [a["ms"] for a in categories[depth]]
        active = [c for c in cases if c["min_slices"] == depth]
        buckets.append({"min_slices": depth, **summary(values, full=False),
                        "total": len(active), "studied": sum(bool(groups[c["id"]]) for c in active),
                        "trend": trend(values)})
    return rows, buckets


def series(attempts):
    times = []
    result = []
    for attempt in attempts:
        times.append(attempt["ms"])
        result.append({"id": attempt["id"], "date": attempt["date"], "ms": attempt["ms"],
                       "mean": mean(times[-5:]), "ao5": trimmed(times, 5),
                       "ao12": trimmed(times, 12)})
    return result
