// Build the offline Quest catalogs. Pass the cubing.js dist/lib/cubing directory,
// the extracted catalogue JSON, and the path to this copy of the trainer.
import {readFileSync, writeFileSync, mkdirSync} from "node:fs";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {buildSkewb} from "./skewb.mjs";

const [library, input, root] = process.argv.slice(2);
const load = name => import(pathToFileURL(resolve(library, name, "index.js")).href);
const {puzzles} = await load("puzzles");
const {Alg} = await load("alg");
const catalogs = JSON.parse(readFileSync(input));
const names = {"2x2": "2x2x2", "3x3": "3x3x3", pyraminx: "pyraminx", megaminx: "megaminx", skewb: "skewb"};
const templates = {};
const models = {};
const normalize = text => text.replace(/[’′]/g, "'").trim();

for (const [event, name] of Object.entries(names)) {
  const loader = puzzles[name];
  const kpuzzle = await loader.kpuzzle();
  const model = {kpuzzle, solved: kpuzzle.defaultPattern(), turns: ["", "U", "U'", "U2"]};
  if (event === "pyraminx") model.turns = ["", "U", "U'"];
  if (event === "megaminx") model.turns.push("U2'");
  const u = kpuzzle.moveToTransformation("U").transformationData;
  model.upper = Object.fromEntries(Object.entries(u).map(([orbit, {permutation}]) => [
    orbit, new Set(permutation.flatMap((piece, index) => piece === index ? [] : [index])),
  ]));
  if (["pyraminx", "megaminx", "skewb"].includes(event)) {
    const svg = (await loader.svg()).replace(/^[\s\S]*?(?=<svg)/, "");
    const stickers = [...svg.matchAll(/id="\w+-l\d+-o\d+"[^>]*style="fill:\s*[^";]+/g)];
    model.stickers = stickers.map(([tag]) => tag.match(/id="(\w+)-l(\d+)-o(\d+)"/).slice(1));
    model.colors = new Map(stickers.map(([tag]) => [
      tag.match(/id="([^"]+)"/)[1], tag.match(/fill:\s*(.+)$/)[1],
    ]));
    templates[event] = svg.replace(/<style[\s\S]*?<\/style>/g, "")
      .replace(/style="fill:\s*([^";]+);?"/g, 'fill="$1"');
  }
  models[event] = model;
}

function isSolved(model, pattern, event) {
  if (event === "2x2" || event === "3x3") {
    return pattern.experimentalIsSolved({ignorePuzzleOrientation: true, ignoreCenterOrientation: true});
  }
  return Object.entries(pattern.patternData).every(([orbit, state]) =>
    state.pieces.every((piece, index) => piece === model.solved.patternData[orbit].pieces[index]
      && (orbit === "CENTERS" || state.orientation[index] === 0)));
}

function stageSolved(key, model, item, pattern) {
  const {CORNERS, EDGES} = pattern.patternData;
  if (key === "2x2-ortega" && item.group.startsWith("Orient")) {
    return [...model.upper.CORNERS].every(i => model.upper.CORNERS.has(CORNERS.pieces[i])
      && CORNERS.orientation[i] === 0);
  }
  if (key === "3x3-zbls" || key === "megaminx-oll" || key === "megaminx-2-look-oll-and-pll") {
    return [["EDGES", EDGES], ["CORNERS", CORNERS]].every(([orbit, state]) => {
      const upper = model.upper[orbit];
      return state.pieces.every((piece, i) => {
        if (!upper.has(i)) return piece === i && state.orientation[i] === 0;
        if (!upper.has(piece)) return false;
        if (key === "3x3-zbls") return orbit !== "EDGES" || state.orientation[i] === 0;
        if (item.group === "Orient the edges") return orbit !== "EDGES" || state.orientation[i] === 0;
        if (state.orientation[i] !== 0) return false;
        if (item.group === "Permute the corners") return orbit !== "CORNERS" || piece === i;
        if (item.group === "Permute the edges") return orbit !== "EDGES" || piece === i;
        return true;
      });
    });
  }
  return false;
}

function verify(model, setup, alg, event, key, item) {
  try {
    const result = setup.applyAlg(alg);
    if (event === "megaminx" && /\by/.test(alg)) {
      // A regrip around U can leave the solved puzzle in a different frame.
      for (const rotation of ["y", "y'", "y2", "y2'"]) {
        if (isSolved(model, result.applyAlg(rotation), event)) return alg;
      }
    }
    for (const turn of model.turns) {
      const position = result.applyAlg(turn);
      if (stageSolved(key, model, item, position) || isSolved(model, position, event)) {
        return [alg, turn].filter(Boolean).join(" ");
      }
    }
  } catch {
    // Alternate source entries can use notation unsupported by the puzzle model.
  }
  return null;
}

function setupShape(model, event, pattern) {
  if (!model.stickers) return null;
  const stickers = model.stickers.map(([orbit, location, orientation]) => {
    const state = pattern.patternData[orbit];
    const count = model.kpuzzle.lookupOrbitDefinition(orbit).numOrientations;
    const face = (Number(orientation) - state.orientation[location] + count) % count;
    const piece = state.pieces[location];
    return model.colors.get(`${orbit}-l${piece}-o${face}`);
  });
  if (stickers.some(color => !color)) throw new Error(`Incomplete ${event} diagram`);
  return {puzzle: event, stickers};
}

for (const [key, items] of Object.entries(catalogs)) {
  const event = key.split("-")[0];
  const model = models[event];
  const cases = [];
  for (const item of items) {
    try {
      const setup = normalize(item.setup);
      const pattern = model.solved.applyAlg(setup);
      const shortest = key === "pyraminx-l3e";
      let solution;
      for (const {alg, auf} of item.options) {
        const moves = normalize(alg);
        const prefixes = new Set([normalize(auf), ...model.turns]);
        for (const prefix of prefixes) {
          const verified = verify(model, pattern, [prefix, moves].filter(Boolean).join(" "), event, key, item);
          if (!verified) continue;
          if (!shortest) {
            solution = verified;
            break;
          }
          const simplified = Alg.fromString(verified).experimentalSimplify({
            cancel: true, puzzleSpecificSimplifyOptions: {quantumMoveOrder: () => 3},
          }).toString();
          if (simplified && (!solution || simplified.split(" ").length < solution.split(" ").length)) {
            solution = simplified;
          }
        }
        if (solution && !shortest) break;
      }
      const solution_origin = solution ? "source" : "inverse_setup";
      solution ??= Alg.fromString(setup).invert().toString();
      if (event === "megaminx") {
        solution = Alg.fromString(solution).experimentalSimplify({
          cancel: true, puzzleSpecificSimplifyOptions: {quantumMoveOrder: () => 5},
        }).toString();
      }
      if (!verify(model, pattern, solution, event, key, item)) {
        throw new Error("Solution does not match the setup");
      }
      const shape = setupShape(model, event, pattern);
      cases.push({
        id: item.id, name: item.name, group: item.group, source: item.source,
        quest: true, solution_origin, setup, solution, shape,
        size: event === "2x2" ? 2 : event === "3x3" ? 3 : null,
        min_slices: [...Alg.fromString(solution).experimentalExpand()].length,
      });
    } catch (error) {
      console.error(key, item.id, item.setup, error.message);
    }
  }
  const [discipline, ...slug] = key.split("-");
  const directory = join(root, "data", `${discipline.replace(/^([23])x[23]$/, "$1")}-${slug.join("-")}`);
  const fallback = cases.filter(item => item.solution_origin === "inverse_setup");
  console.log(key, cases.length, "/", items.length, "inverse:", fallback.length,
    fallback.length < 20 ? fallback.map(item => item.id).join(" ") : "");
  if (cases.length !== items.length) process.exitCode = 1;
  mkdirSync(directory, {recursive: true});
  writeFileSync(join(directory, "algorithms.json"), JSON.stringify({
    version: 1, report: {cards: cases.length, label: "SpeedCube Quest"}, cases,
  }) + "\n");
}

const skewb = buildSkewb(models.skewb, Alg, setupShape);
for (const [key, cards] of Object.entries(skewb)) {
  const directory = join(root, "data", "skewb-" + key);
  mkdirSync(directory, {recursive: true});
  const cases = cards.map((card, i) => ({...card, id: `skewb-${key}-${i + 1}`}));
  writeFileSync(join(directory, "algorithms.json"), JSON.stringify({
    version: 1, report: {cards: cases.length, label: "Skewb"}, cases,
  }) + "\n");
  console.log("Skewb", key, cases.length);
}

writeFileSync(join(root, "static", "js", "quest-templates.js"),
  "// SVG puzzle nets from cubing.js 0.66.1, MPL-2.0.\nexport const questTemplates = "
  + JSON.stringify(templates) + ";\n");
