from collections import Counter

import pytest

from sq1_engine import SOLVED, apply, format_moves, inverse, is_cube_shape, parse


def test_published_kite_and_fist_positions():
    kite = apply(parse("/"))
    assert kite.orientation() == ((0, 2, 3, 5, 6, 7, 9, 10), (0, 1, 3, 4, 6, 8, 9, 11))
    assert not is_cube_shape(kite)
    fist = apply(parse("(1,-1) / (-3,0) /"))
    assert fist.orientation() == ((0, 2, 3, 5, 6, 7, 9, 11), (0, 2, 3, 4, 6, 7, 9, 10))
    assert is_cube_shape(apply(parse("/ (3,0) / (-1,1)"), fist))


def test_permutation_and_inverse():
    assert apply(parse("//")) == SOLVED
    sample = parse("/ (-3,0) / (-2,0) /")
    state = apply(sample)
    assert Counter(state.top + state.bottom) == Counter(SOLVED.top + SOLVED.bottom)
    assert apply(inverse(sample), state) == SOLVED
    assert format_moves(inverse(parse("(1,0) / (3,-2) /"))) == "/ (-3,2) / (-1,0)"
    assert is_cube_shape(apply(parse("(2,-5)")))
    assert parse("(13,-12)") == ((1,0),)


@pytest.mark.parametrize("notation", ["", "1,0", "(0)", "(0,1) garbage", "(0,+ 1)", "(/)"])
def test_invalid_notation(notation):
    with pytest.raises(ValueError):
        parse(notation)


def test_illegal_cut():
    with pytest.raises(ValueError, match="пересекает"):
        apply(parse("(-1,0) /"))
