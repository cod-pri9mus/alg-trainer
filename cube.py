"""Sticker-level simulator for 3×3, 4×4 and 5×5 drill setups."""
import re
from collections import defaultdict
from functools import lru_cache

FACES = {"R": (0, 1), "L": (0, -1), "U": (1, 1), "D": (1, -1),
         "F": (2, 1), "B": (2, -1)}
AXES = {**FACES, "x": (0, 1), "y": (1, 1), "z": (2, 1),
        "M": (0, -1), "E": (1, -1), "S": (2, 1)}
COLORS = {"U": "yellow", "R": "red", "F": "green", "D": "white",
          "L": "orange", "B": "blue"}
OLL_GROUPS = ("oll-dot", "oll-angle", "oll-line", "oll-cross")
TOKEN = re.compile(r"(?:[2-5]?[URFDLB]w|[2-5][URFDLB]|[URFDLBurfdlbMESxyz])(?:2'?|')?")


def moves(text):
    text = text.replace("’", "'").replace("′", "'").strip()
    result = []
    cursor = 0
    while cursor < len(text):
        if text[cursor].isspace():
            cursor += 1
            continue
        token = TOKEN.match(text, cursor)
        if token is None:
            raise ValueError(f"Unsupported notation near {text[cursor:cursor + 16]!r}")
        result.append(token[0].removesuffix("'") if token[0].endswith("2'") else token[0])
        cursor = token.end()
    if not result:
        raise ValueError("Empty algorithm")
    return tuple(result)


def inverse_tokens(sequence):
    return tuple(turn if turn.endswith("2") else turn[:-1] if turn.endswith("'") else turn + "'"
                 for turn in reversed(sequence))


def merge_adjacent_turns(sequence):
    suffixes = ("", "", "2", "'")
    amounts = {"": 1, "2": 2, "'": 3}
    stack = []
    for turn in sequence:
        base = turn.rstrip("2'")
        amount = amounts[turn[len(base):]]
        if stack and stack[-1][0] == base:
            amount = (stack.pop()[1] + amount) % 4
        if amount:
            stack.append((base, amount))
    return tuple(base + suffixes[amount] for base, amount in stack)


@lru_cache(maxsize=3)
def solved(size):
    maximum = size - 1
    values = range(-maximum, maximum + 1, 2)
    result = {}
    for face, (axis, side) in FACES.items():
        normal = tuple(side if i == axis else 0 for i in range(3))
        axes = [i for i in range(3) if i != axis]
        for a in values:
            for b in values:
                position = list(normal)
                position[axis] *= maximum
                position[axes[0]], position[axes[1]] = a, b
                result[(tuple(position), normal)] = face
    return result


def rotate(vector, axis, turns):
    result = list(vector)
    a, b = (axis + 1) % 3, (axis + 2) % 3
    for _ in range(turns % 4):
        result[a], result[b] = -result[b], result[a]
    return tuple(result)


@lru_cache(maxsize=1024)
def turn_mapping(size, token):
    body = token.rstrip("2'")
    amount = 2 if token.endswith("2") else -1 if token.endswith("'") else 1
    n = size - 1
    if body in "xyz":
        axis, side = AXES[body]
        levels = range(-n, n + 1, 2)
    elif body in "MES":
        axis, side = AXES[body]
        levels = (0,) if size % 2 else (-1, 1)
    else:
        face = body.rstrip("w")[-1].upper()
        axis, side = FACES[face]
        width = int(body[0]) if body[0].isdigit() else 2 if "w" in body or body.islower() else 1
        if width > size:
            raise ValueError(f"Turn {token} is out of range for {size}×{size}")
        depths = (width - 1,) if body[0].isdigit() and "w" not in body else range(width)
        levels = tuple(side * (n - 2 * i) for i in depths)
    turns = -side * amount
    return {
        key: (rotate(position, axis, turns), rotate(normal, axis, turns))
        for key in solved(size) for position, normal in (key,) if position[axis] in levels
    }


def apply_cube(size, sequence, state=None):
    state = dict(solved(size) if state is None else state)
    for token in sequence:
        mapping = turn_mapping(size, token)
        state.update({target: state[key] for key, target in mapping.items()})
    return state


def facelets(size, state):
    coords = range(-(size - 1), size, 2)
    back = tuple(reversed(coords))
    n = size - 1
    positions = {
        "U": lambda r, c: (coords[c], n, coords[r]),
        "D": lambda r, c: (coords[c], -n, back[r]),
        "F": lambda r, c: (coords[c], back[r], n),
        "B": lambda r, c: (back[c], back[r], -n),
        "R": lambda r, c: (n, back[r], back[c]),
        "L": lambda r, c: (-n, back[r], coords[c]),
    }
    return {face: [state[(positions[face](r, c), tuple(side if i == axis else 0 for i in range(3)))]
                   for r in range(size) for c in range(size)]
            for face, (axis, side) in FACES.items()}


def pairedness(size, state):
    """Count edge lines with at least two different ordered sticker pairs."""
    n = size - 1
    wings = defaultdict(dict)
    for (position, normal), color in state.items():
        outer = tuple((axis, value) for axis, value in enumerate(position) if abs(value) == n)
        if len(outer) == 2:
            wings[outer].setdefault(position, {})[normal] = color
    return sum(len({tuple(sorted(stickers.items())) for stickers in edge.values()}) > 1
               for edge in wings.values())


def uneven_centers(size, state):
    return sum(len({stickers[r * size + c] for r in range(1, size - 1)
                    for c in range(1, size - 1)}) > 1
               for stickers in facelets(size, state).values())


def oll_group(size, state):
    top = facelets(size, state)["U"]
    middle = size // 2
    rim = (middle, middle * size + size - 1, (size - 1) * size + middle, middle * size)
    oriented = [edge for edge, offset in enumerate(rim) if top[offset] == "U"]
    if len(oriented) == 2:
        return "oll-line" if oriented[1] - oriented[0] == 2 else "oll-angle"
    if len(oriented) in (0, 4):
        return "oll-dot" if not oriented else "oll-cross"
    raise ValueError("OLL parity must be removed before grouping")


def slot_moves(sequence, slot):
    quarter_turns = {"FR": 0, "FL": 1, "BL": 2, "BR": 3}[slot]
    rotations = {"R": "F", "F": "L", "L": "B", "B": "R", "U": "U", "D": "D",
                 "y": "y", "E": "E", "x": "z", "z": "x", "M": "S", "S": "M"}
    result = []
    for token in sequence:
        body = token.rstrip("2'")
        suffix = token[len(body):]
        wide = body.endswith("w")
        face = body.rstrip("w")[-1]
        for _ in range(quarter_turns):
            low = face in "urfdlb"
            flip = face in ("z", "M")
            face = rotations[face.upper() if low else face]
            if low:
                face = face.lower()
            if flip and suffix != "2":
                suffix = "" if suffix == "'" else "'"
        result.append((body[0] if body[0].isdigit() else "") + face + ("w" if wide else "") + suffix)
    return tuple(result)


def fixed_frame(sequence):
    """Absorb x/y/z regrips into the names of subsequent turns."""
    normals = {face: tuple(side if i == axis else 0 for i in range(3))
               for face, (axis, side) in FACES.items()}
    frame = {normal: face for face, normal in normals.items()}
    result = []
    for token in sequence:
        body = token.rstrip("2'")
        suffix = token[len(body):]
        if body in ("x", "y", "z"):
            axis, _ = AXES[body]
            amount = 2 if suffix == "2" else -1 if suffix == "'" else 1
            frame = {rotate(current, axis, -amount): original for current, original in frame.items()}
            continue
        if body in ("M", "E", "S"):
            old = frame[normals[{"M": "L", "E": "D", "S": "F"}[body]]]
            face = {"L": "M", "R": "M", "D": "E", "U": "E", "F": "S", "B": "S"}[old]
            if old in "RUB" and suffix != "2":
                suffix = "" if suffix else "'"
            result.append(face + suffix)
            continue
        wide = body.endswith("w")
        old = body.rstrip("w")[-1]
        face = frame[normals[old.upper()]]
        if old.islower():
            face = face.lower()
        result.append((body[0] if body[0].isdigit() else "") + face + ("w" if wide else "") + suffix)
    return tuple(result)
