"""Catalog definitions and drill generation for regular cubes."""
from cube import apply_cube, facelets, inverse_tokens, merge_adjacent_turns, moves, slot_moves

CUBE_SETS = {
    "3x3": (("3-oll", "OLL"), ("3-pll", "PLL"), ("3-f2l", "F2L")),
    "4x4": (("4-l2e", "L2E"), ("4-oll-parity", "OLL parity"), ("4-pll-parity", "PLL parity"),
            ("4-pll-plus", "PLL + Parity"), ("4-l4e", "L4E"),
            ("4-oll-plus", "OLL + Parity"), ("4-l2c", "L2C"), ("4-half", "Half Centers")),
    "5x5": (("5-l2c", "L2C"), ("5-edges", "Рёбра")),
}
SLOTS = ("FR", "FL", "BL", "BR")
OPPOSITE = {"U":"D", "D":"U", "R":"L", "L":"R", "F":"B", "B":"F"}


def valid_palette(value):
    return (isinstance(value, list) and len(value) == 2
            and all(isinstance(face, str) and face in OPPOSITE for face in value)
            and value[1] not in (value[0], OPPOSITE[value[0]]))


def cube_drill(case, settings, rng):
    size = case["size"]
    solution = moves(case["solution"])
    is_f2l = case["id"].startswith("3-f2l-")
    if is_f2l:
        solution = slot_moves(solution, settings["cube_slot"])
    if case["id"].startswith(("3-", "4-oll", "4-pll")):
        turn = rng.choice(((), ("U",), ("U2",), ("U'",)))
        solution = inverse_tokens(turn) + solution
    if is_f2l:
        solution = merge_adjacent_turns(solution)
    setup = inverse_tokens(solution)
    state = apply_cube(size, setup)
    return " ".join(setup), " ".join(solution), {"size": size, "cube": facelets(size, state)}
