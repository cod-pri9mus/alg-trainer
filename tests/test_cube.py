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
        if "setup" in cases[0]:
            continue
        for case in cases:
            setup, solution, diagram = cube_drill(case, {"cube_slot": "FR"}, Random(32))
            size = case["size"]
            assert all(len(face) == size ** 2 for face in diagram["cube"].values())
            state = apply_cube(size, moves(setup))
            assert apply_cube(size, moves(solution), state) == solved(size)
            if case.get("group") in ("L3E", "L4E") or key == "4-l2e":
                assert pairedness(size, state) == int(case["group"][1])
                assert uneven_centers(size, state) == 0


def test_quest_catalogs_have_every_case_and_a_drawable_source_setup():
    counts = {
        "3-zbll": 472, "3-zbls": 302,
        "2-ortega": 15, "2-cll": 40, "2-eg-1": 40, "2-eg-2": 40, "2-leg-1": 40,
        "2-tcll-plus": 43, "2-tcll-minus": 43, "2-fh": 172, "2-teg-1": 344,
        "2-teg-2": 86, "2-ls": 486,
        "pyraminx-ll": 5, "pyraminx-l3e": 8, "pyraminx-l4e": 37,
        "megaminx-2-look-oll-and-pll": 39, "megaminx-oll": 257, "megaminx-pll": 151,
    }
    fallback = []
    for key, count in counts.items():
        assert key in CUBE_TRAINERS
        cases = verified_cases(DATA / key, cube=True)
        assert len(cases) == count
        for case in cases:
            setup, solution, diagram = cube_drill(case, {}, None)
            assert setup == case["setup"]
            assert solution and case["source"].startswith("https://speedcube.quest/algorithms/")
            if case["size"]:
                assert len(diagram["cube"]) == 6
                assert all(len(face) == case["size"] ** 2 for face in diagram["cube"].values())
            else:
                assert diagram["puzzle"] == key.split("-")[0]
                assert diagram["stickers"] and all(diagram["stickers"])
            if case["solution_origin"] == "inverse_setup":
                fallback.append(case["id"])
                assert moves(solution) == inverse_tokens(moves(setup))
    assert set(fallback) == {"teg-1-d-minus-s5", "teg-1-d-minus-s6", "teg-1-d-minus-tf2", "teg-1-d-minus-t1"}


def test_pyraminx_l3e_matches_the_upper_edge_solved_group():
    l4e = verified_cases(DATA / "pyraminx-l4e", cube=True)
    l3e = verified_cases(DATA / "pyraminx-l3e", cube=True)
    assert {(c["source"], c["setup"], tuple(c["shape"]["stickers"])) for c in l3e} == {
        (c["source"], c["setup"], tuple(c["shape"]["stickers"]))
        for c in l4e if c["group"] == "Upper-Edge Solved"
    }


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


def test_4x4_centers_and_edges_are_distinct_by_the_pieces_being_trained():
    for key in ("4-l2c", "4-l2e", "4-l4e"):
        seen = set()
        for case in verified_cases(DATA / key, cube=True):
            state = apply_cube(4, inverse_tokens(moves(case["solution"])))
            if key == "4-l2c":
                assert uneven_centers(4, state) == 2
                signature = tuple(color for (pos, _), color in state.items()
                                  if sum(abs(v) == 3 for v in pos) == 1)
            else:
                lines = {}
                for (pos, normal), color in state.items():
                    edge = tuple((i, v) for i, v in enumerate(pos) if abs(v) == 3)
                    if len(edge) == 2:
                        lines.setdefault(edge, {}).setdefault(normal, set()).add(color)
                signature = frozenset(edge for edge, sides in lines.items()
                                      if any(len(colors) > 1 for colors in sides.values()))
                assert len(signature) == int(key[3])
                assert uneven_centers(4, state) == 0
            assert signature not in seen
            seen.add(signature)
        assert len(seen) == 12


def test_4x4_parity_survives_every_top_alignment():
    def parity(row):
        assert set(row) == set("FRBL")
        return sum(a > b for i, a in enumerate(row) for b in row[i + 1:]) % 2

    for key in ("4-oll-parity", "4-oll-plus", "4-pll-parity", "4-pll-plus"):
        for case in verified_cases(DATA / key, cube=True):
            for turn in ((), ("U",), ("U2",), ("U'",)):
                rng = Mock()
                rng.choice.return_value = turn
                scramble, alg, diagram = cube_drill(case, {}, rng)
                state = apply_cube(4, moves(scramble))
                assert apply_cube(4, moves(alg), state) == solved(4)
                assert all(value == solved(4)[pos] for pos, value in state.items() if pos[0][1] != 3)
                assert pairedness(4, state) == uneven_centers(4, state) == 0
                faces = facelets(4, state)
                assert faces == diagram["cube"]
                if "oll" in key:
                    assert sum(faces["U"][i] == "U" for i in (1, 4, 7, 13)) in (1, 3)
                else:
                    assert set(faces["U"]) == {"U"}
                    corners, edges = ([faces[side][index] for side in "FRBL"] for index in (0, 1))
                    assert parity(corners) != parity(edges)


def test_cube_drills_merge_redundant_turns_including_auf():
    for key in CUBE_TRAINERS:
        for case in verified_cases(DATA / key, cube=True):
            if "setup" in case:
                continue
            for turn in ((), ("U",), ("U2",), ("U'",)):
                rng = Mock()
                rng.choice.return_value = turn
                scramble, solution, _ = cube_drill(case, {"cube_slot": "FR"}, rng)
                assert moves(scramble) == inverse_tokens(moves(solution))
                for sequence in (moves(solution), moves(case["solution"])):
                    assert all(a.rstrip("2'") != b.rstrip("2'") for a, b in zip(sequence, sequence[1:]))


def test_quest_cube_solutions_reach_the_stage_goal():
    for key in CUBE_TRAINERS:
        for case in verified_cases(DATA / key, cube=True):
            if not case.get("quest") or not case["size"]:
                continue
            size = case["size"]
            start = apply_cube(size, moves(case["setup"]))
            assert start != solved(size)
            result = facelets(size, apply_cube(size, moves(case["solution"]), start))
            if key == "3-zbls":
                assert all(result[f][i] == result[f][4] for f in "FRBL" for i in range(3, 9))
                assert len(set(result["D"])) == 1
                assert all(result["U"][i] == result["U"][4] for i in (1, 3, 5, 7))
            elif key == "2-ortega" and case["group"].startswith("Orient"):
                assert len(set(result["U"])) == len(set(result["D"])) == 1
            else:
                assert all(len(set(face)) == 1 for face in result.values()), case["id"]


def test_skewb_catalogs_have_complete_diagrams_and_unique_cases():
    for stage, count in {"intermediate": 10, "l4c": 4, "l5c": 16, "l2l": 136}.items():
        cases = verified_cases(DATA / ("skewb-" + stage), cube=True)
        assert len(cases) == count
        diagrams = set()
        for case in cases:
            setup, solution, shape = cube_drill(case, {}, None)
            assert shape["puzzle"] == "skewb"
            assert setup and solution and len(shape["stickers"]) == 48
            assert len(set(shape["stickers"])) == 6
            diagrams.add(tuple(shape["stickers"]))
        assert len(diagrams) == count


def test_fto_catalogs_use_timer_notation_and_complete_nets():
    faces = {"U", "F", "L", "R", "BL", "BR", "D", "B"}
    for key, count in {"l2c": 19, "lbt": 95, "1l3t": 179, "2l3t": 44, "3l3t": 17}.items():
        cases = verified_cases(DATA / ("fto-" + key), cube=True)
        assert len(cases) == count
        for case in cases:
            setup, solution, diagram = cube_drill(case, {}, None)
            assert setup == case["setup"] and solution == case["solution"]
            assert all(turn.rstrip("'") in faces for turn in (setup + " " + solution).split())
            assert diagram["puzzle"] == "fto" and len(diagram["stickers"]) == 72
            assert sorted([diagram["stickers"].count(color) for color in set(diagram["stickers"])]) == [9] * 8
