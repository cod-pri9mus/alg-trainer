"""Square-1 piece identities used by the black-U, white-D OBL trainer."""
from itertools import product

from sq1_engine import SOLVED, apply, format_moves, inverse, is_cube_shape, normalize, parse, snapshot

SOURCE = "https://sq1obl.com/learn/cases"
PHASES = sorted(product(range(3), repeat=2), key=lambda pair: (sum(pair), pair))


def oriented(state):
    return (is_cube_shape(state)
            and all(piece < 8 for piece in state.top)
            and all(piece >= 8 for piece in state.bottom))


def colored_snapshot(state):
    data = snapshot(state)
    data["colors"] = tuple(
        tuple("black" if layer[unit] < 8 else "white" for unit in starts)
        for layer, starts in zip((state.top, state.bottom), data["layers"]))
    return data


def pattern(state):
    """Retain mirrors and layer order, collapse only rotations and color reversal."""
    layers = []
    for layer, starts in zip((state.top, state.bottom), state.orientation()):
        ends = starts[1:] + (starts[0] + 12,)
        layers.append(tuple((b - a, int(layer[a] >= 8)) for a, b in zip(starts, ends)))

    def canonical(invert):
        result = []
        for layer in layers:
            pieces = tuple((width, color ^ invert) for width, color in layer)
            result.append(min(pieces[i:] + pieces[:i] for i in range(len(pieces))))
        return tuple(result)

    return "/".join("".join(str(color) for _, color in layer)
                    for layer in min(canonical(0), canonical(1)))


def setup_options(solution):
    """Invert the alg from each legal solved cube phase."""
    for phase in PHASES:
        setup = ((phase,) if phase != (0, 0) else ()) + inverse(solution)
        try:
            state = apply(setup)
            if not is_cube_shape(state) or oriented(state) or not oriented(apply(solution, state)):
                continue
        except ValueError:
            continue
        yield setup, state


class OblScrambles:
    snapshot = staticmethod(colored_snapshot)
    phases = tuple(product((0, 3, 6, -3), repeat=2))

    def __init__(self, rng):
        self.rng = rng
        self.remaining = {}

    def generate(self, case):
        phases = self.remaining.get(case["id"])
        if not phases:
            phases = list(self.phases)
            self.rng.shuffle(phases)
            self.remaining[case["id"]] = phases
        phase = phases.pop()
        setup = parse(case["base_setup"])
        if phase != (0, 0):
            if setup[0] is None:
                setup = (phase,) + setup
            else:
                combined = tuple(normalize(a + b) for a, b in zip(phase, setup[0]))
                setup = ((combined,) if combined != (0, 0) else ()) + setup[1:]
        state = apply(setup, SOLVED)
        return format_moves(setup), self.snapshot(state)
