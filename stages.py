"""Validation and sticker rendering for Square-1 training stages."""
from obl import OblScrambles, colored_snapshot, oriented
from sq1_engine import SOLVED, is_cube_shape, rotate

VANDENBERGH_STAGES = ("co", "eo", "cp", "ep")
STAGES = (*VANDENBERGH_STAGES, "pbl")
CORNERS = frozenset((1, 3, 5, 7, 8, 10, 12, 14))
CORNER_ORDER = ((1, 3, 5, 7), (8, 10, 12, 14))
EDGE_ORDER = ((0, 2, 4, 6), (15, 9, 11, 13))
FACE_COLORS = ("#ed555a", "#4cc879", "#ff9b46", "#569cff")
SIDE_STICKERS = {}
for edges, corners in zip(EDGE_ORDER, CORNER_ORDER):
    for index, (edge, corner) in enumerate(zip(edges, corners)):
        SIDE_STICKERS[edge] = (FACE_COLORS[index],)
        SIDE_STICKERS[corner] = (FACE_COLORS[index], FACE_COLORS[(index + 1) % 4])


def corners_oriented(state):
    return all((piece < 8) == (i == 0) for i, layer in enumerate((state.top, state.bottom))
               for piece in layer if piece in CORNERS)


def corners_permuted(state):
    for layer, reference in zip((state.top, state.bottom), CORNER_ORDER):
        corners = tuple(dict.fromkeys(piece for piece in layer if piece in CORNERS))
        if not any(corners == reference[i:] + reference[:i] for i in range(4)):
            return False
    return True


def stage_ready(stage, state):
    if not is_cube_shape(state):
        return False
    if stage == "eo":
        return corners_oriented(state)
    if stage in ("cp", "ep", "pbl"):
        return oriented(state) and (stage != "ep" or corners_permuted(state))
    return True


def stage_solved(stage, state):
    if not is_cube_shape(state):
        return False
    if stage == "co":
        return corners_oriented(state)
    if stage == "eo":
        return oriented(state)
    if stage == "cp":
        return oriented(state) and corners_permuted(state)
    if stage == "pbl":
        return state == SOLVED
    return all(any(rotate(reference, i) == layer for i in range(12))
               for layer, reference in zip((state.top, state.bottom), (SOLVED.top, SOLVED.bottom)))


def permutation_snapshot(state):
    result = colored_snapshot(state)
    result["sides"] = tuple(
        tuple(SIDE_STICKERS[layer[unit]] for unit in starts)
        for layer, starts in zip((state.top, state.bottom), result["layers"])
    )
    return result


def pbl_case_key(state):
    """Identify a permutation case regardless of the initial U/D alignment."""
    return tuple(min(rotate(layer, i) for i in range(12)) for layer in (state.top, state.bottom))


def pbl_snapshot(state):
    return {**permutation_snapshot(state), "show_equator": True}


class PermutationScrambles(OblScrambles):
    # A common quarter turn preserves the side-color relationships.
    phases = tuple((turn, turn) for turn in (0, 3, 6, -3))
    snapshot = staticmethod(permutation_snapshot)


class PblScrambles(OblScrambles):
    # Keep the published alignment so the displayed algorithm also solves AUF.
    phases = ((0, 0),)
    snapshot = staticmethod(pbl_snapshot)
