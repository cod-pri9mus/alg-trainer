"""Build source-backed and generated Rubik's cube drills from saved catalogs."""
import argparse
from collections import deque
from pathlib import Path
from random import Random

from bs4 import BeautifulSoup

from cube import (apply_cube, facelets, fixed_frame, inverse_tokens, moves, oll_group, pairedness,
                  slot_moves, solved, uneven_centers)
from cube_catalog import SLOTS
from storage import DATA, atomic_json

SPEED_DB = "https://speedcubedb.com/a/"
EXPECTED = {"3x3-OLL":57, "3x3-PLL":21, "3x3-F2L":41, "4x4-OLLParity":3,
            "4x4-PLLParity":22, "5x5-L2C":18, "5x5-L2E":13}


def published(directory, slug):
    soup = BeautifulSoup((directory / (slug + ".html")).read_bytes(), "html.parser")
    rows = [(row["data-alg"].strip(), [alg.get_text(" ", strip=True)
                                     for alg in row.select(".formatted-alg")])
            for row in soup.select(".singlealgorithm[data-alg]")]
    if len(rows) != EXPECTED[slug]:
        raise ValueError(f"{slug}: expected {EXPECTED[slug]} cards, found {len(rows)}")
    return rows


def lower_layers(size, state, *, slot=False):
    return all(color == solved(size)[key] or (slot and key[0][0] > 0 and key[0][2] > 0)
               for key, color in state.items() if key[0][1] < size - 1)


def candidate(size, variants, key):
    for raw in variants:
        try:
            sequence = fixed_frame(moves(raw))
            if not sequence:
                continue
            options = (slot_moves(sequence, slot) for slot in SLOTS) if key == "3-f2l" else (sequence,)
            for solution in options:
                state = apply_cube(size, inverse_tokens(solution))
                if state == solved(size):
                    continue
                top = set(facelets(size, state)["U"])
                if key == "3-f2l":
                    valid = lower_layers(size, state, slot=True) and not lower_layers(size, state)
                elif key in ("3-oll", "4-oll-parity"):
                    valid = lower_layers(size, state) and top != {"U"}
                elif key in ("3-pll", "4-pll-parity", "4-pll-plus"):
                    valid = lower_layers(size, state) and top == {"U"}
                elif key == "5-l2c":
                    valid = uneven_centers(size, state) == 2
                else:
                    valid = uneven_centers(size, state) == 0 and pairedness(size, state) in (1, 2)
                if valid:
                    return solution, raw
        except ValueError:
            continue
    raise ValueError(f"{key}: could not verify any published algorithm in {variants[:1]}")


def card(key, index, name, size, solution, source, notation=None, group=None):
    result = {"id": f"{key}-{index:02}", "name": name, "size": size, "min_slices": len(solution),
              "solution": " ".join(solution), "source": source, "verified": True}
    if notation:
        result["source_notation"] = notation
    if group:
        result["group"] = group
    return result


def imported(directory, slug, key, *, filter_rows=lambda name: True, group=None):
    size = int(slug[0])
    source = SPEED_DB + slug.replace("-", "/", 1)
    result = []
    for name, variants in published(directory, slug):
        if filter_rows(name):
            solution, raw = candidate(size, variants, key)
            result.append(card(key, len(result) + 1, name, size, solution, source, raw, group))
    return result


def generated(key, group, size, patterns, predicate, source, *, limit=12):
    cases, signatures = [], set()
    for setup in patterns:
        state = apply_cube(size, setup)
        if not predicate(state):
            continue
        signature = tuple(state.values())
        if signature in signatures:
            continue
        signatures.add(signature)
        cases.append(card(key, len(cases) + 1, f"{group} {len(cases) + 1}", size,
                          inverse_tokens(setup), source, group=group))
        if len(cases) == limit:
            return cases
    raise ValueError(f"{key}: only {len(cases)} distinct exercise patterns")


def half_center_cases():
    home = solved(4)
    center_keys = [key for key in home if sum(abs(v) == 3 for v in key[0]) == 1]
    turns = ("Rw", "Rw'", "Rw2", "U", "U'", "U2")
    queue = deque([((), home)])
    seen = {tuple(home[key] for key in center_keys)}
    patterns = {5: [], 7: [], 9: []}

    # Rw and U leave the F/D/B left center bars and the three non-U cross edges intact.
    while queue:
        setup, state = queue.popleft()
        depth = len(setup)
        if depth in patterns and setup[-1].startswith("Rw") and uneven_centers(4, state) == 4:
            patterns[depth].append(setup)
        if depth >= max(patterns):
            continue
        for turn in turns:
            if setup and setup[-1][0] == turn[0]:
                continue
            next_state = apply_cube(4, (turn,), state)
            signature = tuple(next_state[key] for key in center_keys)
            if signature in seen:
                continue
            seen.add(signature)
            queue.append((setup + (turn,), next_state))
    rng = Random(479)
    setups = [setup for group in patterns.values() for setup in rng.sample(group, 4)]
    return [card("4-half", index, f"Half Centers {index}", 4, inverse_tokens(setup),
                 None, group="Half Centers") for index, setup in enumerate(setups, 1)]


def build(directory):
    result = {
        "3-oll": imported(directory, "3x3-OLL", "3-oll"),
        "3-pll": imported(directory, "3x3-PLL", "3-pll"),
        "3-f2l": imported(directory, "3x3-F2L", "3-f2l"),
        "4-oll-parity": imported(directory, "4x4-OLLParity", "4-oll-parity"),
        "4-pll-parity": imported(directory, "4x4-PLLParity", "4-pll-parity",
                                 filter_rows=lambda name: name.endswith("Parity")),
        "4-pll-plus": imported(directory, "4x4-PLLParity", "4-pll-plus",
                               filter_rows=lambda name: not name.endswith("Parity")),
        "5-l2c": imported(directory, "5x5-L2C", "5-l2c"),
    }
    two_edges = imported(directory, "5x5-L2E", "5-edges", group="L2E")
    edge_source = SPEED_DB + "5x5/L2E"
    center_source = SPEED_DB + "5x5/L2C"
    pure = moves(next(case["solution"] for case in result["4-oll-parity"] if case["name"] == "Pure"))
    result["4-oll-plus"] = []
    for index, case in enumerate(result["3-oll"], 1):
        sequence = moves(case["solution"])
        case["group"] = oll_group(3, apply_cube(3, inverse_tokens(sequence)))
        # The middle layer of a 3×3 corresponds to both inner layers of a 4×4.
        lifted = tuple("3" + turn[0].upper() + "w" + turn[1:] if turn[0] in "urfdlb"
                       else "3" + turn if turn[:2] in ("Uw", "Rw", "Fw", "Dw", "Lw", "Bw")
                       else turn for turn in sequence)
        result["4-oll-plus"].append(card("4-oll-plus", index, case["name"] + " + Parity", 4,
                                         pure + lifted, case["source"], group=case["group"]))
    for case in result["4-oll-parity"]:
        case["group"] = "oll-cross"
    rng = Random(479)
    edge_pairing = moves(two_edges[0]["solution"])
    face_turns = ("R", "R'", "U", "U'", "F", "F'", "B", "B'", "L", "L'", "D", "D'")

    def edge_patterns(combined):
        for _ in range(1500):
            frame = tuple(rng.choices(face_turns, k=2))
            alg = frame + edge_pairing + inverse_tokens(frame)
            yield edge_pairing + alg if combined else alg

    for key, n, count in (("4-l2e",4,2), ("4-l4e",4,4), ("5-l3e",5,3), ("5-l4e",5,4)):
        result[key] = generated(key, f"L{count}E", n, edge_patterns(count > 2),
                                lambda state: uneven_centers(n, state) == 0 and pairedness(n, state) == count,
                                edge_source)

    def center_patterns():
        for _ in range(1200):
            yield tuple(rng.choices(("Rw", "Rw'", "Rw2", "U", "U'", "U2"), k=7))

    result["4-l2c"] = generated("4-l2c", "L2C", 4, center_patterns(),
                                 lambda state: uneven_centers(4, state) == 2, center_source)
    result["4-half"] = half_center_cases()
    result["5-edges"] = two_edges + result.pop("5-l3e") + result.pop("5-l4e")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    options = parser.parse_args()
    for key, cases in build(options.directory).items():
        atomic_json(DATA / key / "algorithms.json", {"version": 1, "cases": cases})
        print(key, len(cases))


if __name__ == "__main__":
    main()
