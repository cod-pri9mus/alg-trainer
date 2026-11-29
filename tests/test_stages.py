from random import Random

from app import verified_cases
from obl import OblScrambles
from scramble_generator import add_final_turn
from sq1_engine import apply, parse, step
from stages import PermutationScrambles, stage_ready, stage_solved
from storage import DATA


def test_all_source_cases_and_generated_scrambles():
    for stage, expected_count in {"co": 7, "eo": 7, "cp": 8, "ep": 49}.items():
        cases = verified_cases(DATA / stage, stage=stage)
        assert len(cases) == expected_count
        generator = (PermutationScrambles if stage in ("cp", "ep") else OblScrambles)(Random(193))
        for case in cases:
            assert any(parse(text, bare=True) == parse(case["solution"]) for text in case["source_algorithms"])
            for _ in generator.phases:
                scramble, shape = generator.generate(case)
                state = apply(parse(scramble))
                assert stage_ready(stage, state) and not stage_solved(stage, state)
                assert stage_solved(stage, apply(parse(case["solution"]), state))
                assert shape == generator.snapshot(state)
                step(state, None)
                rotated, solution, _ = add_final_turn(scramble, case["solution"], generator.rng,
                                                       snapshotter=generator.snapshot)
                assert stage_solved(stage, apply(parse(solution), apply(parse(rotated))))
