from collections import Counter
from itertools import product

from shape_solver import distances, neighbors


def layer_patterns(total):
    if total == 0:
        yield ()
    for width in (1, 2):
        if width <= total:
            for tail in layer_patterns(total - width):
                yield (width,) + tail


def test_reachability_and_minimality():
    independent_layers = {min(p[i:] + p[:i] for i in range(len(p))) for p in layer_patterns(12)}
    possible = {(a, b) for a, b in product(independent_layers, repeat=2)
                if a.count(2) + b.count(2) == 8}
    calculated = distances()
    assert set(calculated) == possible
    assert Counter(calculated.values()) == {0:1, 1:1, 2:3, 3:13, 4:44, 5:74, 6:32, 7:2}
    for shape, depth in calculated.items():
        options = [calculated[other] for other in neighbors(shape)]
        assert all(abs(other - depth) <= 1 for other in options)
        if depth:
            assert min(options) == depth - 1
