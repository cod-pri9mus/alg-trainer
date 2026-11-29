"""Session queue and bounded practice weights."""
from collections import defaultdict
from random import Random
from statistics import mean, median
from uuid import uuid4
from cube_catalog import cube_drill

from scramble_generator import Scrambles, add_final_turn
from statistics_service import trend


def weights(cases, history):
    groups = defaultdict(list)
    for attempt in history:
        groups[attempt["case_id"]].append(attempt["ms"])
    depths = defaultdict(list)
    for case in cases:
        values = groups[case["id"]]
        if len(values) >= 3:
            depths[case["min_slices"]].append(mean(values[-5:]))
    if sum(len(group) for group in depths.values()) < 2:
        return [1.0] * len(cases)
    result = []
    for case in cases:
        values = groups[case["id"]]
        if not values:
            result.append(3.0)
            continue
        peers = depths[case["min_slices"]]
        baseline = median(peers) if len(peers) >= 2 else 0
        speed = mean(values[-5:]) / baseline if baseline else 1.0
        change = trend(values) or 0
        weight = speed + 1 / (1 + len(values)) + max(-0.35, min(0.35, change))
        result.append(max(0.4, min(4.0, weight)))
    return result


class Queue:
    def __init__(self, rng=None, *, scrambles=Scrambles, cube=False):
        self.rng = rng or Random()
        self.scrambles = scrambles(self.rng)
        self.cube = cube
        self.config = None
        self.remaining = []
        self.done = 0
        self.last = None
        self.current = None

    def configuration(self, ids, settings):
        common = (tuple(ids), settings["mode"], settings["active_session"])
        return common + (settings["cube_slot"],) if self.cube else common

    def next(self, cases, settings, history):
        if self.current is not None:
            return self.current
        selected = settings["selected"]
        pool = [case for case in cases if selected is None or case["id"] in selected]
        ids = [case["id"] for case in pool]
        config = self.configuration(ids, settings)
        if config != self.config:
            self.config = config
            self.remaining = []
            self.done = 0
        if not pool:
            return None
        if settings["mode"] == "weak":
            eligible = [case for case in pool if case["id"] != self.last] or pool
            table = dict(zip(ids, weights(pool, history)))
            chosen = self.rng.choices(eligible, [table[c["id"]] for c in eligible])[0]
        elif settings["mode"] == "random":
            chosen = self.rng.choice(pool)
        else:
            if not self.remaining:
                self.remaining = ids[:]
                self.rng.shuffle(self.remaining)
                self.done = 0
            if len(self.remaining) > 1 and self.remaining[0] == self.last:
                self.remaining[0], self.remaining[1] = self.remaining[1], self.remaining[0]
            next_id = self.remaining.pop(0)
            chosen = next(case for case in pool if case["id"] == next_id)
        self.last = chosen["id"]
        if self.cube:
            scramble, solution, shape = cube_drill(chosen, settings, self.rng)
        else:
            scramble, shape = self.scrambles.generate(chosen)
            solution = chosen["solution"]
            if settings["final_turn"]:
                scramble, solution, shape = add_final_turn(
                    scramble, solution, self.rng, snapshotter=self.scrambles.snapshot)
        self.current = {
            "id": str(uuid4()), "case_id": chosen["id"], "name": chosen["name"],
            "min_slices": chosen["min_slices"], "solution": solution,
            "scramble": scramble, "shape": shape, "mode": settings["mode"],
            "session_id": settings["active_session"], "progress": self.done,
            "pool_count": len(pool),
        }
        return self.current

    def advance(self, *, skipped=False):
        if self.current is None:
            return
        if self.current["mode"] == "shuffle":
            if skipped:
                self.remaining.append(self.current["case_id"])
            else:
                self.done += 1
        self.current = None
