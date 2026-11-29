from random import Random
from unittest.mock import Mock

from app import CUBE_TRAINERS, verified_cases
from cube import (apply_cube, facelets, inverse_tokens, moves, oll_group, pairedness,
                  slot_moves, solved, uneven_centers)
from cube_catalog import SLOTS, cube_drill, valid_palette
from storage import DATA


def test_every_cube_catalog_has_valid_reversible_drills():
    for key in CUBE_TRAINERS:
        cases = verified_cases(DATA / key, cube=True)
        assert cases
        for case in cases:
            setup, solution, diagram = cube_drill(case, {"cube_slot": "FR"}, Random(32))
            size = case["size"]
            assert all(len(face) == size ** 2 for face in diagram["cube"].values())
            state = apply_cube(size, moves(setup))
            assert apply_cube(size, moves(solution), state) == solved(size)
            if case.get("group") in ("L3E", "L4E") or key == "4-l2e":
                assert pairedness(size, state) == int(case["group"][1])
                assert uneven_centers(size, state) == 0


def test_f2l_targets_only_the_selected_slot_below_u():
    slots = {"FR": (1, 1), "FL": (-1, 1), "BL": (-1, -1), "BR": (1, -1)}
    home = solved(3)
    for case in verified_cases(DATA / "3-f2l", cube=True):
        for slot in SLOTS:
            sx, sz = slots[slot]
            state = apply_cube(3, inverse_tokens(slot_moves(moves(case["solution"]), slot)))
            disturbed = [(x, z) for ((x, y, z), normal), value in state.items()
                         if y < 2 and value != home[((x, y, z), normal)]]
            assert disturbed and all(sx * x > 0 and sz * z > 0 for x, z in disturbed)


def test_f2l_merges_adjacent_turns_for_every_top_alignment():
    for case in verified_cases(DATA / "3-f2l", cube=True):
        for slot in SLOTS:
            original = slot_moves(moves(case["solution"]), slot)
            for turn in ((), ("U",), ("U2",), ("U'",)):
                rng = Mock()
                rng.choice.return_value = turn
                setup, solution, _ = cube_drill(case, {"cube_slot": slot}, rng)
                solution = moves(solution)
                assert all(a.rstrip("2'") != b.rstrip("2'") for a, b in zip(solution, solution[1:]))
                assert moves(setup) == inverse_tokens(solution)
                assert apply_cube(3, moves(setup)) == apply_cube(3, inverse_tokens(original) + turn)


def test_oll_parity_groups_match_the_paired_edges_after_the_parity_fix():
    parity = verified_cases(DATA / "4-oll-parity", cube=True)
    pure = moves(next(case["solution"] for case in parity if case["name"] == "Pure"))
    for case in verified_cases(DATA / "4-oll-plus", cube=True):
        setup = apply_cube(4, inverse_tokens(moves(case["solution"])))
        after_parity = apply_cube(4, pure, setup)
        assert pairedness(4, after_parity) == 0
        assert oll_group(4, after_parity) == case["group"]
    assert all(case["group"] == "oll-cross" for case in parity)


def test_half_centers_preserve_three_bars_and_cross_edges():
    home = solved(4)
    cross_keys = [key for key in home if key[0][0] == -3 and key[0][1] != 3
                  and sum(abs(coord) == 3 for coord in key[0]) == 2]
    center_patterns = set()
    cases = verified_cases(DATA / "4-half", cube=True)
    for case in cases:
        solution = moves(case["solution"])
        assert len(solution) == case["min_slices"]
        assert all(a[0] != b[0] for a, b in zip(solution, solution[1:]))
        setup = apply_cube(4, inverse_tokens(solution))
        faces = facelets(4, setup)
        for face, column in (("F", 1), ("D", 1), ("B", 2)):
            assert faces[face][4 + column] == faces[face][8 + column] == face
        assert all(setup[key] == home[key] for key in cross_keys)
        assert uneven_centers(4, setup) == 4
        center_patterns.add(tuple(faces[face][index] for face in faces for index in (5, 6, 9, 10)))
    assert len(center_patterns) == len(cases) == 12


def test_cube_palette_rejects_equal_and_opposite_faces():
    assert valid_palette(["D", "F"])
    assert not valid_palette(["U", "D"])
    assert not valid_palette(["R", "R"])
