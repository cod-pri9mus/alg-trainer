from random import Random
from time import perf_counter

from scramble_generator import Scrambles, add_final_turn
from sq1_engine import apply, is_cube_shape, parse, snapshot
from storage import DATA, read_json


def test_every_case_one_hundred_physical_variants():
    started = perf_counter()
    generator = Scrambles(Random(2091))
    cases = read_json(DATA / "algorithms.json")["cases"]
    counts = []
    for case in cases:
        physical = set()
        solution = parse(case["solution"])
        for _ in range(100):
            scramble, shape = generator.generate(case)
            state = apply(parse(scramble))
            assert apply((None, None), state) == state
            assert list(map(list, state.orientation())) == case["orientation"]
            assert shape["layers"] == state.orientation()
            assert is_cube_shape(apply(solution, state))
            physical.add(state)
        counts.append(len(physical))
    duration = perf_counter() - started
    print(f"{len(cases)} cases, {sum(counts)} unique, min {min(counts)}, "
          f"{generator.fallbacks} fallbacks, {duration:.2f}s")
    assert min(counts) == 100
    assert generator.fallbacks == 0
    assert duration < 30


def test_final_turn_keeps_the_cut_legal_and_preserves_the_source_solution():
    rng = Random(113)
    generator = Scrambles(rng)
    for case in read_json(DATA / "algorithms.json")["cases"]:
        original = case["solution"]
        for _ in range(12):
            base, _ = generator.generate(case)
            scramble, solution, shape = add_final_turn(base, original, rng)
            moves = parse(scramble)
            solution_moves = parse(solution)
            assert moves[:-1] == parse(base)
            assert all(moves[-1])
            assert solution_moves[1:] == parse(original)
            state = apply(moves)
            assert shape == snapshot(state)
            assert apply((None, None), state) == state
            assert apply(solution_moves[:1], state) == apply(parse(base))
            assert is_cube_shape(apply(solution_moves, state))
