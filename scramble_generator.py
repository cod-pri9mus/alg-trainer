"""Generate short, shape-preserving physical permutations before a verified setup."""
import logging
from collections import defaultdict, deque
from random import Random

from sq1_engine import apply, format_moves, inverse, is_cube_shape, normalize, parse, snapshot, step


def simplify(moves):
    result = []
    for move in moves:
        if result and result[-1] is None and move is None:
            result.pop()
        elif result and result[-1] is not None and move is not None:
            previous = result.pop()
            combined = tuple(normalize(a + b) for a, b in zip(previous, move))
            if combined != (0, 0):
                result.append(combined)
        elif move != (0, 0):
            result.append(None if move is None else tuple(map(normalize, move)))
    return tuple(result)


def add_final_turn(scramble, solution, rng, *, snapshotter=snapshot):
    state = apply(parse(scramble))
    # A positive turn moves boundary m to index 0 and boundary m+6 to index 6.
    cut_turns = [
        [normalize(turn) for turn in boundaries if turn and (turn + 6) % 12 in boundaries]
        for boundaries in state.orientation()
    ]
    turn = tuple(rng.choice(options) for options in cut_turns)
    setup_turn = format_moves((turn,))
    undo_turn = format_moves(inverse((turn,)))
    return f"{scramble} {setup_turn}", f"{undo_turn} {solution}", snapshotter(step(state, turn))


class Scrambles:
    snapshot = staticmethod(snapshot)

    def __init__(self, rng=None):
        self.rng = rng or Random()
        self.recent = defaultdict(lambda: deque(maxlen=120))
        self.fallbacks = 0

    def generate(self, case):
        setup = parse(case["base_setup"])
        solution = parse(case["solution"])
        reference = apply(setup)
        for _ in range(32):
            before_top, before_bottom, inner_top, inner_bottom, after_top, after_bottom = (
                3 * self.rng.randrange(4) for _ in range(6)
            )
            if (inner_top, inner_bottom) == (0, 0):
                continue
            prefix = ((before_top, before_bottom - 1), None, (inner_top, inner_bottom),
                      None, (after_top, after_bottom + 1))
            moves = simplify(prefix + setup)
            state = apply(moves)
            if state == reference or state in self.recent[case["id"]]:
                continue
            if state.orientation() == reference.orientation() and is_cube_shape(apply(solution, state)):
                self.recent[case["id"]].append(state)
                return format_moves(moves), snapshot(state)
        self.fallbacks += 1
        logging.warning("Использован базовый сетап для %s", case["id"])
        return case["base_setup"], snapshot(reference)
