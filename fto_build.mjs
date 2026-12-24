// Build and verify the FTO catalogs with cubing.js 0.66.1.
import {mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";

const [library, input, root] = process.argv.slice(2);
const load = name => import(pathToFileURL(resolve(library, name, "index.js")).href);
const {puzzles} = await load("puzzles");
const {Alg} = await load("alg");
const loader = puzzles.fto;
const puzzle = await loader.kpuzzle();
const home = puzzle.defaultPattern();
const identity = puzzle.identityTransformation();
const source = JSON.parse(readFileSync(input));
const faces = ["U", "F", "R", "L", "B", "BL", "BR", "D"];
const opposite = {U:"D", D:"U", R:"BL", BL:"R", L:"BR", BR:"L", F:"B", B:"F"};
const normals = {U:[1,1,1], L:[1,1,-1], R:[-1,1,1], B:[1,-1,1]};
for (const name of ["U", "L", "R", "B"]) normals[opposite[name]] = normals[name].map(x => -x);
const edgeFront = {U:"U", D:"D", F:"R", R:"BR", L:"F", B:"BL", BL:"L", BR:"B"};
const cornerFront = Object.fromEntries(faces.map(name => [name, name]));
const rotations = [];
for (const axes of [[0,1,2], [1,2,0], [2,0,1], [1,0,2], [0,2,1], [2,1,0]]) {
  const parity = (axes[1] - axes[0] + 3) % 3 === 1 ? 1 : -1;
  for (const x of [1,-1]) for (const y of [1,-1]) {
    const sign = [x, y, x * y * parity];
    rotations.push(Object.fromEntries(faces.map(face => {
      const position = axes.map((axis, i) => normals[face][axis] * sign[i]).join();
      return [face, faces.find(name => normals[name].join() === position)];
    })));
  }
}

const macro = {S:"R' L R L'", H:"R B' R' B", N:"R' L' R L"};
const tokens = seq => [...Alg.fromString(seq).experimentalExpand()].map(move => move.toString());

function fixedMoves(text) {
  let frame = cornerFront;
  const result = [];
  for (const token of text.replace(/[’′]/g, "'").replace(/[\[\]]/g, "").trim().split(/\s+/)) {
    const sliceTurn = token.match(/^2(BL|BR|[URFLBD])('?)$/);
    if (sliceTurn) {
      result.push("2" + frame[sliceTurn[1]] + sliceTurn[2]);
      continue;
    }
    const hold = token.match(/^\{([A-Z]+),([A-Z]+)\}$/);
    if (hold) {
      const up = frame[hold[1]], front = frame[hold[2]];
      const layout = normals[up].filter((x, i) => x !== normals[front][i]).length === 1 ? edgeFront : cornerFront;
      const rotation = rotations.find(r => r[layout.U] === up && r[layout.F] === front);
      if (!rotation) throw Error("Invalid FTO regrip " + token);
      frame = Object.fromEntries(faces.map(face => [face, rotation[layout[face]]]));
      continue;
    }
    const match = token.match(/^(BL|BR|[UFRLBD]|bl|br|[ufrlbd]|[SHN])([ws]?)(2?)('?)$/);
    if (!match) throw Error("Unrecognized FTO move " + token);
    const [, name, layer, twice, prime] = match;
    if (name in macro) {
      const alg = Alg.fromString(macro[name]);
      const moves = tokens((prime ? alg.invert() : alg).toString());
      const expanded = twice ? [...moves, ...moves] : moves;
      result.push(...expanded.map(move => frame[move.replace("'", "")] + (move.endsWith("'") ? "'" : "")));
    } else {
      const face = frame[name.toUpperCase()];
      const wide = layer === "w" || name === name.toLowerCase();
      const base = wide ? face.toLowerCase() : layer === "s" ? "2" + face : face;
      result.push(base + (Boolean(twice) !== Boolean(prime) ? "'" : ""));
    }
  }
  return result.join(" ");
}

const svg = (await loader.svg()).replace(/^[\s\S]*?(?=<svg)/, "");
const entries = [...svg.matchAll(/id="(\w+)-l(\d+)-o(\d+)"[^>]*style="fill:\s*([^";]+)/g)];
const colors = new Map(entries.map(([, orbit, i, o, color]) => [[orbit, i, o].join(), color]));
const centerFace = [];
for (const part of svg.split(/(?=<g id="[A-Z]+")/)) {
  const match = part.match(/^<g id="([A-Z]+)"/);
  if (!match) continue;
  for (const [, index] of part.matchAll(/id="CENTERS-l(\d+)-o0"/g)) centerFace[index] = match[1];
}
if (entries.length !== 72 || centerFace.length !== 24) throw Error("Incomplete FTO geometry");

function render(pattern) {
  return entries.map(([, orbit, i, o]) => {
    const data = pattern.patternData[orbit];
    const count = puzzle.lookupOrbitDefinition(orbit).numOrientations;
    const color = colors.get([orbit, data.pieces[i], (Number(o) + count - data.orientation[i]) % count].join());
    if (!color) throw Error("Missing FTO sticker color");
    return color;
  });
}

function mappedFace(rotation, face) {
  const index = centerFace.indexOf(face);
  return centerFace[rotation.transformationData.CENTERS.permutation[index]];
}

// Express wide and slice moves as outer turns plus a physical regrip.
// Accumulate the regrips, then absorb them into the names of later turns.
function outerMoves(text, initial = identity) {
  let frame = initial;
  const result = [];
  for (const token of text ? tokens(text) : []) {
    const part = token.match(/^(2?)([A-Za-z]+)('?)$/);
    if (!part) throw Error("Unexpected FTO token " + token);
    const [, slice, name, prime] = part;
    const face = name.toUpperCase();
    const rotated = mappedFace(frame, face);
    const other = mappedFace(frame, opposite[face]);
    if (slice || name !== face) {
      if (slice) result.push(rotated + (prime ? "" : "'"));
      result.push(other + prime);
      frame = frame.applyTransformation(puzzle.moveToTransformation(face + "v" + prime));
    } else {
      result.push(rotated + prime);
    }
  }
  const moves = Alg.fromString(result.join(" ")).experimentalSimplify({
    cancel:true, puzzleSpecificSimplifyOptions:{quantumMoveOrder: () => 3},
  }).toString();
  const full = initial.applyTransformation(puzzle.algToTransformation(text));
  if (!puzzle.algToTransformation(moves).applyTransformation(frame).isIdentical(full)) {
    throw Error("FTO outer-turn conversion mismatch: " + text);
  }
  return {moves, frame};
}

const solvedColors = render(home).join();
const solved = pattern => render(pattern).join() === solvedColors;
const aligned = pattern => ["", "U", "U'"].some(turn => solved(pattern.applyAlg(turn)));
const moved = (pattern, orbit) => pattern.patternData[orbit].pieces.flatMap((piece, i) =>
  piece !== i || pattern.patternData[orbit].orientation[i] ? [i] : []);
const movedColors = pattern => pattern.patternData.CENTERS.pieces.flatMap((piece, i) =>
  centerFace[piece] === centerFace[i] ? [] : [i]);
const uCorners = new Set(moved(home.applyMove("U"), "C4RNER"));
const finalLayer = pattern => ["", "U", "U'"].some(turn => {
  const state = pattern.applyAlg(turn);
  return !moved(state, "EDGES").length && moved(state, "C4RNER").every(i => uCorners.has(i));
});

const rotationWords = [identity];
const rotationKeys = new Set([faces.join()]);
for (const frame of rotationWords) {
  for (const move of ["Uv", "F_Dv"]) {
    const next = frame.applyTransformation(puzzle.moveToTransformation(move));
    const key = faces.map(face => mappedFace(next, face)).join();
    if (!rotationKeys.has(key)) {
      rotationKeys.add(key);
      rotationWords.push(next);
    }
  }
}
if (rotationWords.length !== 24) throw Error("Incomplete FTO rotations");

function renameMoves(sequence, frame) {
  return tokens(sequence).map(move => mappedFace(frame, move.replace("'", ""))
    + (move.endsWith("'") ? "'" : "")).join(" ");
}

function caseFrom(key, item, setupFixed, solutionFixed) {
  const start = outerMoves(setupFixed);
  const finish = outerMoves(solutionFixed, start.frame);
  let position = home.applyAlg(start.moves);
  const result = position.applyAlg(finish.moves).applyTransformation(finish.frame);
  if (!position.applyTransformation(start.frame).isIdentical(home.applyAlg(setupFixed))
      || !result.isIdentical(home.applyAlg(setupFixed).applyAlg(solutionFixed))) throw Error("FTO case mismatch");
  let setup = start.moves;
  let solution = finish.moves;
  if (/l3t$/.test(key) && !finalLayer(position)) {
    const orientation = rotationWords.find(frame => finalLayer(home.applyAlg(renameMoves(setup, frame))));
    if (!orientation) throw Error("Setup is outside L3T for " + item.name);
    setup = renameMoves(setup, orientation);
    solution = renameMoves(solution, orientation);
    position = home.applyAlg(setup);
  }
  return {
    id: `fto-${key}-${item.id}`, name:item.name, group:item.group, source:item.source,
    setup, solution, size:null, min_slices:tokens(solution).length,
    shape:{puzzle:"fto", stickers:render(position)},
  };
}

// Test candidates in their source orientation before removing regrips for the timer.
function selectLastTriples(key, item) {
  for (const option of item.options) {
    const alg = fixedMoves(option);
    const setup = item.setup ? fixedMoves(item.setup) : Alg.fromString(alg).invert().toString();
    const state = home.applyAlg(setup);
    if (aligned(state)) continue;
    const result = state.applyAlg(alg);
    const offset = ["", "U", "U'"].find(t => solved(result.applyAlg(t)));
    const partial = ["PF", "TL"].includes(item.group);
    if (offset === undefined && (!partial || !finalLayer(result) || render(result).join() === render(state).join())) continue;
    try { return caseFrom(key, item, setup, [alg, offset].filter(Boolean).join(" ")); }
    catch (error) { if (!error.message.startsWith("Setup is outside L3T")) throw error; }
  }
  const details = item.options.map(option => {
    const alg = fixedMoves(option);
    const state = home.applyAlg(item.setup ? fixedMoves(item.setup) : Alg.fromString(alg).invert().toString());
    const result = state.applyAlg(alg);
    return [alg, finalLayer(state), aligned(state), aligned(result), moved(state,"C4RNER"), moved(state,"EDGES")];
  });
  throw Error("Unverified " + key + " " + item.name + " " + JSON.stringify(details));
}

const lbtSolved = pattern => moved(pattern, "C4RNER").every(i => uCorners.has(i));
function selectLbt(item) {
  for (const option of item.options) {
    if (!/^[\s\w'{},\[\]]+$/.test(option)) continue;
    let alg;
    try { alg = fixedMoves(option); } catch { continue; }
    const frames = item.id === "case-1" ? rotationWords : [identity];
    for (const frame of frames) {
      const variant = tokens(alg).map(move => {
        const [, slice, name, prime] = move.match(/^(2?)([A-Za-z]+)('?)$/);
        const face = mappedFace(frame, name.toUpperCase());
        return slice + (name === name.toLowerCase() ? face.toLowerCase() : face) + prime;
      }).join(" ");
      const setup = Alg.fromString(variant).invert().toString();
      const start = home.applyAlg(setup);
      if (aligned(start)) continue;
      const changed = moved(start, "C4RNER").filter(i => !uCorners.has(i));
      if (changed.length > 1 || (lbtSolved(start) && finalLayer(start) && !movedColors(start).length)) continue;
      return caseFrom("lbt", item, setup, variant);
    }
  }
  throw Error("Unverified LBT " + item.name);
}

function selectCenters() {
  const cards = [];
  const seen = new Set();
  const triggers = ["U R D R' U' R D' R'", "U L' D' L U' L' D L",
    "U B D' B' U' B D B'", "R B BL B' R' B BL' B'"];
  const moves = triggers.flatMap(alg => [alg, Alg.fromString(alg).invert().toString()]);
  const queue = [{setup:"", position:home}];
  for (const {setup, position} of queue) {
    const locations = movedColors(position);
    if (locations.some(i => !["F", "U"].includes(centerFace[i]))) throw Error("L2C moved a solved center");
    const signature = position.patternData.CENTERS.pieces.map(i => centerFace[i]).join();
    if (seen.has(signature)) continue;
    seen.add(signature);
    if (locations.length) {
      const id = cards.length + 1;
      const item = {id, name:"L2C " + id, group:`${locations.length / 2} misplaced per face`,
        source:"https://note.com/wajimaji/n/nc06ea912d878#58bc7243-afb4-4c37-89ef-0b0a3dbdeb90"};
      const simple = Alg.fromString(setup).experimentalSimplify({
        cancel:true, puzzleSpecificSimplifyOptions:{quantumMoveOrder: () => 3},
      });
      cards.push(caseFrom("l2c", item, simple.toString(), simple.invert().toString()));
    }
    for (const move of moves) {
      queue.push({setup:[setup, move].filter(Boolean).join(" "), position:position.applyAlg(move)});
    }
  }
  if (cards.length !== 19) throw Error("Incomplete L2C center layouts");
  return cards;
}

const catalogs = {l2c:selectCenters()};
for (const [key, items] of Object.entries(source)) {
  catalogs[key] = [];
  for (const item of items) {
    try { catalogs[key].push(key === "lbt" ? selectLbt(item) : selectLastTriples(key, item)); }
    catch (error) { throw new Error(`Invalid FTO card ${item.id}`, {cause:error}); }
  }
}
const expected = {l2c:19, lbt:95, "1l3t":179, "2l3t":44, "3l3t":17};
for (const [key, cases] of Object.entries(catalogs)) {
  if (cases.length !== expected[key]) throw Error("Incomplete FTO set " + key);
  const nextStage = key === "2l3t" ? {PF:"TCP"} : key === "3l3t" ? {PF:"TL", TL:"LT"} : {};
  const stages = new Map(Object.values(nextStage).map(group => [
    group, new Set(cases.filter(card => card.group === group).flatMap(card =>
      ["", "U", "U'"].map(turn => render(home.applyAlg(card.setup).applyAlg(turn)).join()))),
  ]));
  for (const card of cases) {
    const position = home.applyAlg(card.setup);
    const result = position.applyAlg(card.solution);
    const next = nextStage[card.group];
    if (aligned(position) || (next ? !stages.get(next).has(render(result).join()) : !aligned(result))) {
      throw Error("Displayed FTO case does not reach its stage goal: " + card.id);
    }
  }
}
for (const [key, cases] of Object.entries(catalogs)) {
  const dir = join(root, "data", "fto-" + key);
  mkdirSync(dir, {recursive:true});
  writeFileSync(join(dir, "algorithms.json"), JSON.stringify({
    version:1, report:{cards:cases.length, label:"FTO"}, cases,
  }) + "\n");
  console.log(key, cases.length);
}
const diagram = svg.replace(/style="fill:\s*([^";]+);?"/g, 'fill="$1"').replace(/<title>fto<\/title>/, "");
writeFileSync(join(root, "static", "js", "fto-template.js"),
  "// FTO SVG net from cubing.js 0.66.1, MPL-2.0.\nexport const ftoTemplate = " + JSON.stringify(diagram) + ";\n");
