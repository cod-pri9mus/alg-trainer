// Generate Sarah-style last-two-layer positions. The first layer is on D.
// Keys omit the invisible rotation of square center stickers.
function signature(pattern) {
  const {CORNERS, CENTERS} = pattern.patternData;
  return CORNERS.pieces.join("") + CORNERS.orientation.join("") + CENTERS.pieces.join("");
}

const rotations = ["", "y", "y2", "y'"];
const triggers = ["x2 R' B R B' x2", "x2 B R' B' R x2"];
const faceNames = "FRDULB";
const source = "https://sarah.cubing.net/skewb/my-method";

function centerCycles(pieces) {
  const visited = new Set();
  const cycles = [];
  for (let start = 0; start < pieces.length; start++) {
    if (visited.has(start) || pieces[start] === start) continue;
    let pos = start;
    const cycle = [];
    do {
      cycle.push(faceNames[pos]);
      visited.add(pos);
      pos = pieces.indexOf(pos);
    } while (pos !== start);
    cycles.push("(" + cycle.join(" ") + ")");
  }
  return cycles.join(" ") || "Skip";
}

function lastLayerPositions(solved) {
  const generators = rotations.flatMap((turn, i) =>
    triggers.map(alg => [turn, alg, rotations[(4 - i) % 4]].filter(Boolean).join(" ")));
  const queue = [""];
  const seen = new Set();
  const representatives = new Map();
  for (const setup of queue) {
    const pattern = solved.applyAlg(setup);
    const key = signature(pattern);
    if (seen.has(key)) continue;
    seen.add(key);
    for (const trigger of generators) queue.push([setup, trigger].filter(Boolean).join(" "));
    if (!setup) continue;
    // Fix the corner pattern before naming the position of the U center.
    const versions = rotations.map((turn, i) => {
      const alg = [turn, setup, rotations[(4 - i) % 4]].filter(Boolean).join(" ");
      const state = solved.applyAlg(alg);
      return {alg, state, key: signature(state)};
    }).sort((a, b) => a.key.localeCompare(b.key));
    representatives.set(versions[0].key, versions[0]);
  }
  if (seen.size !== 540 || representatives.size !== 136) throw Error("Incomplete Skewb orbit");
  return [...representatives.values()].sort((a, b) => a.key.localeCompare(b.key));
}

// Bidirectional search using the four standard move axes, which fix UFR.
function makeSolver(solved, Alg) {
  const turns = ["R", "R'", "L", "L'", "U", "U'", "B", "B'"];
  const table = new Map([[signature(solved), ""]]);
  let frontier = [{pattern: solved, path: ""}];
  for (let depth = 0; depth < 6; depth++) {
    const next = [];
    for (const {pattern, path} of frontier) {
      for (const turn of turns) {
        const state = pattern.applyMove(turn);
        const key = signature(state);
        if (table.has(key)) continue;
        const seq = (path + " " + turn).trim();
        table.set(key, seq);
        next.push({pattern: state, path: seq});
      }
    }
    frontier = next;
  }
  return (alg) => {
    const twist = solved.applyAlg(alg).patternData.CORNERS.orientation[3];
    const regrip = ["", "y' x'", "x y"][twist];
    const start = solved.applyAlg((regrip + " " + alg).trim());
    if (start.patternData.CORNERS.orientation[3]) throw Error("Invalid Skewb frame");
    const queue = [{pattern: start, path: "", depth: 0}];
    const seen = new Set();
    for (const {pattern, path, depth} of queue) {
      const key = signature(pattern);
      if (seen.has(key)) continue;
      seen.add(key);
      if (table.has(key)) {
        const tail = Alg.fromString(table.get(key)).invert().toString();
        const solution = [path, tail, regrip].filter(Boolean).join(" ");
        if (signature(solved.applyAlg(alg).applyAlg(solution)) !== signature(solved)) {
          throw Error("Skewb solution failed");
        }
        return solution;
      }
      if (depth === 5) continue;
      for (const turn of turns) {
        queue.push({pattern: pattern.applyMove(turn), path: (path + " " + turn).trim(), depth: depth + 1});
      }
    }
    throw Error("No Skewb solution found");
  };
}

export function buildSkewb(model, Alg, diagram) {
  const {solved} = model;
  const solve = makeSolver(solved, Alg);
  const sets = {l2l: [], intermediate: [], l5c: [], l4c: []};
  const intermediate = new Map();
  for (const {alg, state} of lastLayerPositions(solved)) {
    const {CORNERS, CENTERS} = state.patternData;
    const twisted = CORNERS.orientation.filter(Boolean).length;
    const kind = {0: "L5C", 2: "Peanut", 4: "Pi"}[twisted];
    const center = faceNames[CENTERS.pieces.indexOf(3)];
    const group = twisted ? kind + " · U → " + center : center === "U" ? "L4C" : "L5C";
    const name = group + " · " + centerCycles(CENTERS.pieces);
    // Include the regrip to keep the solved layer on D throughout the catalog.
    const solution = solve(alg);
    const setup = Alg.fromString(solution).invert().toString();
    const displayed = solved.applyAlg(setup);
    if (signature(displayed) !== signature(state)
        || signature(displayed.applyAlg(solution)) !== signature(solved)) throw Error("Skewb setup mismatch");
    const card = {
      name, group, source, setup, solution, shape: diagram(model, "skewb", displayed),
      size: null, min_slices: solution.split(" ").filter(t => /^[RLUB]/.test(t)).length,
    };
    sets.l2l.push(card);
    if (!twisted) {
      sets.l5c.push(card);
      if (center === "U") sets.l4c.push(card);
    } else if (!intermediate.has(group) || intermediate.get(group).min_slices > card.min_slices) {
      intermediate.set(group, card);
    }
  }
  sets.intermediate = [...intermediate.values()].map(c => {
    // Leave an L4C finish, so the intermediate drill ends with two opposite sides.
    const {setup} = sets.l2l.find(other => other.group === c.group && other !== c);
    const state = solved.applyAlg(setup);
    const result = state.applyAlg(c.solution);
    const {CORNERS, CENTERS} = result.patternData;
    if (CORNERS.orientation.some(Boolean) || CORNERS.pieces.some((piece, i) => piece !== i)
        || CENTERS.pieces[2] !== 2 || CENTERS.pieces[3] !== 3 || signature(result) === signature(solved)) {
      throw Error("Skewb intermediate goal mismatch");
    }
    return {...c, setup, shape: diagram(model, "skewb", state), name: c.group, group: c.group.split(" · ")[0]};
  });
  const expected = {l2l: 136, intermediate: 10, l5c: 16, l4c: 4};
  for (const [key, cards] of Object.entries(sets)) {
    if (cards.length !== expected[key]) throw Error("Unexpected Skewb count for " + key);
    for (const card of cards) {
      const {CORNERS, CENTERS} = solved.applyAlg(card.setup).patternData;
      if (CENTERS.pieces[2] !== 2 || [2, 4, 5, 7].some(i => CORNERS.pieces[i] !== i || CORNERS.orientation[i])) {
        throw Error("Skewb first layer disturbed");
      }
    }
  }
  return sets;
}
