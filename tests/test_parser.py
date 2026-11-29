from collections import Counter
from bs4 import BeautifulSoup

import pytest

from parser import INVERT_SETUP_CASES, case_from_row, diagram_layer, import_html
from sq1_engine import SOLVED, State, apply, inverse, parse
from storage import DATA, read_json
from app import verified_cases


def test_database_matches_source_diagrams_and_legal_solutions():
    db = read_json(DATA / "algorithms.json")
    cases = verified_cases(DATA)
    assert len(cases) == db["report"]["imported"]
    assert Counter(c["min_slices"] for c in cases) == {
        int(key): value for key, value in db["report"]["categories"].items()}
    by_id = {c["id"]: c for c in cases}
    for case in cases:
        diagram = State(*(diagram_layer(layer) for layer in case["source_diagram"]))
        assert list(map(list, diagram.orientation())) == case["orientation"]
        if case["mirror_id"]:
            assert by_id[case["mirror_id"]]["mirror_id"] == case["id"]


def test_reject_partial_download():
    with pytest.raises(ValueError):
        import_html("<h1>Service unavailable</h1>")


def test_catalog_keeps_all_published_algorithms_and_certifies_status():
    from itertools import product

    from parser import solves
    from sq1_engine import apply, is_cube_shape, parse, step

    db = read_json(DATA / "algorithms.json")
    catalog = db["source_catalog"]
    report = db["report"]
    cases = {case["id"]: case for case in db["cases"]}
    assert len({card["id"] for card in catalog}) == report["cards"] == 170
    statuses = Counter()
    for card in catalog:
        for entry in card["algorithms"]:
            status = entry["status"]
            statuses[status] += 1
            moves = parse(entry["notation"], bare=True)
            state = apply(parse(card["setup"], bare=True))
            if status == "verified_with_rotation":
                state = step(state, entry["rotation"])
            if status == "invalid":
                assert not any(solves(moves, step(state, offset)) for offset in product(range(12), repeat=2))
            else:
                assert is_cube_shape(apply(moves, state))
            case = cases.get(card["id"])
            if case and entry["source_order"] == case["source_order"]:
                assert status == "verified"
                assert moves == parse(case["solution"])
    assert statuses == report["algorithm_statuses"] == {
        "verified": 164, "verified_with_rotation": 2, "invalid": 7}
    assert sum(statuses.values()) == report["source_algorithms"] == 173


def test_only_the_seven_reviewed_cases_use_inverse_setups():
    db = read_json(DATA / "algorithms.json")
    cases = db["cases"]
    derived = [case for case in cases if case["solution_origin"] == "inverse_setup"]
    assert len(cases) == db["report"]["imported"] == 169
    assert {case["id"] for case in derived} == INVERT_SETUP_CASES
    assert [case["name"] for case in derived] == db["report"]["derived_from_setup"]
    assert db["report"]["rejected"] == []
    for case in derived:
        setup, solution = parse(case["base_setup"]), parse(case["solution"])
        assert solution == inverse(setup)
        assert case["source_order"] is None
        assert apply(setup + solution) == SOLVED



def test_site_id_and_first_legal_algorithm_are_stable():
    html = """
    <article class="singlealgorithm" data-alg="Kite / Kite">
      <h2><a href="a/SQ1/SQ1CS/Kite_/_Kite">Kite / Kite</a></h2>
      <div class="sqcube" data-t="ececCECE" data-b="CECEecec"></div>
      <div class="setup-case"><a>/</a></div>
      <div class="formatted-alg">(1,0) /</div>
      <div class="formatted-alg">/</div>
      <div data-algid="10749"></div>
    </article>
    """
    card = BeautifulSoup(html, "html.parser").article
    result = case_from_row(card)
    assert result["id"] == "scdb-10749"
    assert result["min_slices"] == 1
    assert result["solution"] == "/"
    assert result["source_order"] == 2
    assert case_from_row(card) == result
