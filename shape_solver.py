"""Breadth-first search on ordered layers modulo independent rotations."""
from collections import deque
from functools import lru_cache
from itertools import product

from sq1_engine import SOLVED, rotate, signature


@lru_cache(maxsize=None)
def cut_positions(widths):
    units = tuple(index for index, width in enumerate(widths) for _ in range(width))
    return tuple({layer for turn in range(12)
                  if (layer := rotate(units, turn))[0] != layer[-1] and layer[5] != layer[6]})


def neighbors(shape):
    for top, bottom in product(*(cut_positions(layer) for layer in shape)):
        # IDs must remain unique across layers when exchanging halves.
        bottom = tuple(piece + 12 for piece in bottom)
        yield signature(bottom[:6] + top[6:]), signature(top[:6] + bottom[6:])


@lru_cache(maxsize=1)
def distances():
    target = SOLVED.shape()
    result = {target: 0}
    pending = deque([target])
    while pending:
        shape = pending.popleft()
        for adjacent in neighbors(shape):
            if adjacent not in result:
                result[adjacent] = result[shape] + 1
                pending.append(adjacent)
    return result


def key(shape):
    return "/".join("".join(map(str, layer)) for layer in shape)
