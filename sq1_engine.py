"""Square-1 indexed counterclockwise from above, starting at one end of the cut."""
import re
from dataclasses import dataclass

TURN = r"([+-]?[0-9]{1,8})\s*,\s*([+-]?[0-9]{1,8})"
TOKEN = re.compile(rf"/|\(\s*{TURN}\s*\)")


def normalize(number):
    return (number + 5) % 12 - 5


def parse(text, *, bare=False):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Пустая последовательность")
    pattern = re.compile(rf"{TOKEN.pattern}|{TURN}") if bare else TOKEN
    result = []
    cursor = 0
    while cursor < len(text):
        if text[cursor].isspace():
            cursor += 1
            continue
        match = pattern.match(text, cursor)
        if match is None:
            raise ValueError(f"Неверная нотация у позиции {cursor + 1}")
        if match[0] == "/":
            result.append(None)
        else:
            groups = [int(value) for value in match.groups() if value is not None]
            result.append(tuple(map(normalize, groups)))
        cursor = match.end()
    return tuple(result)


def format_moves(moves):
    return " ".join("/" if move is None else f"({move[0]},{move[1]})" for move in moves)


def inverse(moves):
    return tuple(None if move is None else tuple(normalize(-n) for n in move)
                 for move in reversed(moves))


def rotate(values, steps):
    steps %= 12
    return values[-steps:] + values[:-steps] if steps else values


def layer_widths(layer):
    starts = [i for i in range(12) if layer[i] != layer[i - 1]]
    return tuple((b - a) % 12 for a, b in zip(starts, starts[1:] + starts[:1]))


def signature(layer):
    widths = layer_widths(layer)
    return min(widths[i:] + widths[:i] for i in range(len(widths)))


@dataclass(frozen=True)
class State:
    top: tuple
    bottom: tuple
    flipped: bool = False

    def orientation(self):
        return tuple(tuple(i for i in range(12) if layer[i] != layer[i - 1])
                     for layer in (self.top, self.bottom))

    def shape(self):
        return signature(self.top), signature(self.bottom)


SOLVED = State((0, 1, 1, 2, 3, 3, 4, 5, 5, 6, 7, 7),
               (8, 8, 9, 10, 10, 11, 12, 12, 13, 14, 14, 15))
SQUARE = signature(SOLVED.top)


def is_cube_shape(state):
    return state.shape() == (SQUARE, SQUARE)


def step(state, move):
    top, bottom = state.top, state.bottom
    if move is not None:
        return State(rotate(top, -move[0]), rotate(bottom, -move[1]), state.flipped)
    if any(layer[0] == layer[-1] or layer[5] == layer[6] for layer in (top, bottom)):
        raise ValueError("Слайс пересекает деталь")
    return State(bottom[:6] + top[6:], top[:6] + bottom[6:], not state.flipped)


def apply(moves, state=SOLVED):
    for move in moves:
        state = step(state, move)
    return state


def snapshot(state):
    return {"layers": state.orientation(), "flipped": state.flipped}
