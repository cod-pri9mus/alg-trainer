from itertools import combinations, product
from random import Random
from shutil import copyfile

from app import create_app, verified_cases
from obl import OblScrambles, colored_snapshot, oriented, pattern
from scramble_generator import add_final_turn
from sq1_engine import SOLVED, State, apply, parse, step
from storage import DATA, read_json


def test_catalog_covers_every_unoriented_color_pattern():
    database = read_json(DATA / "obl" / "algorithms.json")
    cases = verified_cases(DATA / "obl", obl=True)
    assert len(cases) == 185
    assert sum(len(case["source_algorithms"]) for case in cases) == database["report"]["source_algorithms"]
    assert all(case["source_kind"] == "best" and case["min_slices"] == case["solution_slices"]
               for case in cases)

    # Assign four black edges and four black corners to the 16 cube slots.
    top, bottom = (tuple(dict.fromkeys(layer)) for layer in (SOLVED.top, SOLVED.bottom))
    slots = top + bottom
    edges = [i for i, piece in enumerate(slots) if piece in (0, 2, 4, 6, 9, 11, 13, 15)]
    corners = [i for i in range(16) if i not in edges]
    expected = set()
    for black_edges, black_corners in product(combinations(edges, 4), combinations(corners, 4)):
        black = set(black_edges + black_corners)
        colored = tuple((piece % 8) + (0 if i in black else 8) for i, piece in enumerate(slots))
        mapped = dict(zip(slots, colored))
        state = State(tuple(mapped[p] for p in SOLVED.top), tuple(mapped[p] for p in SOLVED.bottom))
        expected.add(pattern(state))
    actual = {case["obl_pattern"] for case in cases}
    assert len(expected) == 186
    assert actual | {pattern(SOLVED)} == expected


def test_all_scramble_variants_and_final_ud_keep_the_case():
    generator = OblScrambles(Random(26))
    for case in verified_cases(DATA / "obl", obl=True):
        variants = set()
        for _ in range(16):
            scramble, shape = generator.generate(case)
            state = apply(parse(scramble))
            variants.add(state)
            assert shape == colored_snapshot(state)
            assert pattern(state) == case["obl_pattern"]
            assert oriented(apply(parse(case["solution"]), state))
            step(state, None)
            rotated, solution, adjusted = add_final_turn(
                scramble, case["solution"], generator.rng, snapshotter=generator.snapshot)
            final = apply(parse(rotated))
            step(final, None)
            assert adjusted == colored_snapshot(final)
            assert oriented(apply(parse(solution), final))
        assert len(variants) == 16


def test_obl_ui_and_catalog_use_black_u_white_d(tmp_path):
    copyfile(DATA / "obl" / "algorithms.json", tmp_path / "algorithms.json")
    client = create_app(tmp_path, obl=True).test_client()
    assert "OBL Trainer" in client.get("/").text
    result = client.get("/api/bootstrap").json
    assert len(result["cases"]) == 185
    assert result["catalog"]["solved_shape"]["colors"] == [["black"] * 8, ["white"] * 8]
