from random import Random
from unittest.mock import patch

from storage import DATA, DEFAULTS, read_json
from training import Queue, weights

CASES = read_json(DATA / "algorithms.json")["cases"][:4]


def test_shuffle_cycle_and_boundary():
    queue = Queue(Random(13))
    settings = DEFAULTS["settings"]
    seen = []
    for _ in range(12):
        current = queue.next(CASES, settings, [])
        seen.append(current["case_id"])
        queue.advance()
    for start in (0, 4, 8):
        assert len(set(seen[start:start+4])) == 4
    assert seen[3] != seen[4] and seen[7] != seen[8]


def test_skip_and_deferred_pool():
    queue = Queue(Random(3))
    settings = DEFAULTS["settings"]
    old = queue.next(CASES, settings, [])
    assert queue.next(CASES, {**settings, "selected":[]}, []) == old
    queue.advance(skipped=True)
    assert old["case_id"] in queue.remaining and queue.done == 0
    assert queue.next(CASES, {**settings, "selected":[]}, []) is None
    one = {**settings, "selected":[old["case_id"]]}
    first = queue.next(CASES, one, [])
    queue.advance()
    assert queue.next(CASES, one, [])["scramble"] != first["scramble"]


def test_weights_and_weak_repeat():
    cases = [{"id": str(i), "min_slices": depth} for i, depth in enumerate([2,2,7,7,7])]
    history = [{"case_id": str(i), "ms": ms} for i, ms in enumerate([1000,2000,5000,5500]) for _ in range(5)]
    values = weights(cases, history)
    assert values[1] > values[3] > values[2] and values[4] == 3
    assert all(.4 <= w <= 4 for w in values)
    assert weights(cases, history[:2]) == [1.0] * 5
    queue = Queue(Random(7))
    old = None
    for _ in range(20):
        current = queue.next(CASES, {**DEFAULTS["settings"], "mode":"weak"}, [])
        assert current["case_id"] != old
        old = current["case_id"]
        queue.advance()


def test_random_draws_from_the_full_selected_pool_each_time():
    rng = Random(9)
    queue = Queue(rng)
    selected = CASES[1:3]
    settings = {**DEFAULTS["settings"], "mode": "random",
                "selected": [case["id"] for case in selected]}
    with patch.object(rng, "choice", return_value=selected[0]) as choose:
        first = queue.next(CASES, settings, [])
        queue.advance(skipped=True)
        second = queue.next(CASES, settings, [{"case_id": selected[0]["id"], "ms": 200}])
    assert [call.args for call in choose.call_args_list] == [(selected,), (selected,)]
    assert first["case_id"] == second["case_id"] == selected[0]["id"]
    assert first["scramble"] != second["scramble"]
    assert second["progress"] == 0
