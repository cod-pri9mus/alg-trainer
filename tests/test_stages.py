from random import Random

from app import create_trainer, verified_cases
from obl import OblScrambles
from scramble_generator import add_final_turn
from sq1_engine import SOLVED, apply, parse, step
from stages import (PblScrambles, PermutationScrambles, pbl_case_key, stage_ready,
                    stage_solved)
from storage import DATA
from werkzeug.test import Client
from werkzeug.wrappers import Response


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


def test_pbl_covers_all_distinct_cases_and_solves_the_equator():
    cases = verified_cases(DATA / "pbl", stage="pbl")
    generator = PblScrambles(Random(193))
    home = {piece: i for i, piece in enumerate(dict.fromkeys(SOLVED.top + SOLVED.bottom))}
    seen = {pbl_case_key(SOLVED)}
    for case in cases:
        scramble, shape = generator.generate(case)
        position = apply(parse(scramble))
        key = pbl_case_key(position)
        assert key not in seen
        seen.add(key)
        order = [home[piece] for piece in dict.fromkeys(position.top + position.bottom)]
        assert sum(a > b for i, a in enumerate(order) for b in order[i+1:]) % 2 == 0
        assert shape["show_equator"] and shape["flipped"] == position.flipped
        assert all(len(layer) == 8 for layer in shape["sides"])
        assert apply(parse(case["solution"]), position) == SOLVED
        rotated, solution, diagram = add_final_turn(scramble, case["solution"], generator.rng,
                                                   snapshotter=generator.snapshot)
        rotated_state = apply(parse(rotated))
        step(rotated_state, None)
        assert pbl_case_key(rotated_state) == key and diagram["show_equator"]
        assert apply(parse(solution), rotated_state) == SOLVED
    assert len(cases) == 967


def test_square1_menu_opens_pbl_with_all_cases():
    client = Client(create_trainer(), Response)
    assert b'value="/pbl/"' in client.get("/").data
    assert b"PBL Trainer" in client.get("/pbl/").data
    assert len(client.get("/pbl/api/bootstrap").json["cases"]) == 967
