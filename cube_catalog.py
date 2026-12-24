"""Catalog definitions and drill generation for regular cubes."""
from cube import apply_cube, facelets, inverse_tokens, merge_adjacent_turns, moves, slot_moves

CUBE_SETS = {
    "2x2": (("2-ortega", "Ortega"), ("2-cll", "CLL"), ("2-eg-1", "EG-1"), ("2-eg-2", "EG-2"),
            ("2-leg-1", "LEG-1"), ("2-tcll-plus", "TCLL+"), ("2-tcll-minus", "TCLL−"),
            ("2-fh", "FH"), ("2-teg-1", "TEG-1"), ("2-teg-2", "TEG-2"), ("2-ls", "LS")),
    "3x3": (("3-oll", "OLL"), ("3-pll", "PLL"), ("3-f2l", "F2L"), ("3-zbll", "ZBLL"), ("3-zbls", "ZBLS")),
    "4x4": (("4-l2e", "L2E"), ("4-oll-parity", "OLL parity"), ("4-pll-parity", "PLL parity"),
            ("4-pll-plus", "PLL + Parity"), ("4-l4e", "L4E"),
            ("4-oll-plus", "OLL + Parity"), ("4-l2c", "L2C"), ("4-half", "Half Centers")),
    "5x5": (("5-l2c", "L2C"), ("5-edges", "Рёбра")),
    "pyraminx": (("pyraminx-ll", "LL"), ("pyraminx-l3e", "L3E"), ("pyraminx-l4e", "L4E")),
    "skewb": (("skewb-intermediate", "CLL + U"), ("skewb-l4c", "L4C"),
              ("skewb-l5c", "L5C"), ("skewb-l2l", "L2L")),
    "fto": (("fto-l2c", "L2C"), ("fto-lbt", "LBT"), ("fto-1l3t", "1-Look L3T"),
            ("fto-2l3t", "2-Look L3T"), ("fto-3l3t", "3-Look L3T")),
    "megaminx": (("megaminx-2-look-oll-and-pll", "2-Look OLL & PLL"),
                 ("megaminx-oll", "OLL"), ("megaminx-pll", "PLL")),
}
NON_CUBES = {"pyraminx": "Пирамидка", "megaminx": "Мегаминкс", "skewb": "Скьюб", "fto": "FTO"}
SLOTS = ("FR", "FL", "BL", "BR")
OPPOSITE = {"U":"D", "D":"U", "R":"L", "L":"R", "F":"B", "B":"F"}


def valid_palette(value):
    return (isinstance(value, list) and len(value) == 2
            and all(isinstance(face, str) and face in OPPOSITE for face in value)
            and value[1] not in (value[0], OPPOSITE[value[0]]))


def cube_drill(case, settings, rng):
    size = case["size"]
    if "setup" in case:
        setup = case["setup"]
        shape = case["shape"]
        if size:
            shape = {"size": size, "cube": facelets(size, apply_cube(size, moves(setup)))}
        return setup, case["solution"], shape
    solution = moves(case["solution"])
    is_f2l = case["id"].startswith("3-f2l-")
    if is_f2l:
        solution = slot_moves(solution, settings["cube_slot"])
    if case["id"].startswith(("3-", "4-oll", "4-pll")):
        turn = rng.choice(((), ("U",), ("U2",), ("U'",)))
        solution = inverse_tokens(turn) + solution
    solution = merge_adjacent_turns(solution)
    setup = inverse_tokens(solution)
    state = apply_cube(size, setup)
    return " ".join(setup), " ".join(solution), {"size": size, "cube": facelets(size, state)}
