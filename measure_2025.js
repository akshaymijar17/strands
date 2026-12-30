// Runs the unmodified 2025 pages' code without a browser. Usage: node measure_2025.js
const fs = require("fs"), path = require("path"), vm = require("vm");
const RUNS = 20000;

function load(file, extra = "") {
  const html = fs.readFileSync(path.join(__dirname, file), "utf8");
  const elements = {};
  const element = () => ({ dataset: {}, classList: { add() {}, remove() {}, contains() {} },
    addEventListener() {}, appendChild() {}, innerHTML: "" });
  const document = { createElement: element, addEventListener() {},
    getElementById: id => (elements[id] ??= element()) };
  const quiet = { log() {}, warn() {}, error() {}, table() {} };
  const context = vm.createContext({ document, console: quiet });
  vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1] + extra, context);
  return { elements, context };
}

console.log("Strands.html shows:", load("Strands.html").elements.grid.innerHTML);

// Same placement loop as generateGrid(), using the page's own functions, but recording the result.
const { context } = load("Strands_2.html", `
globalThis.trial = () => {
  const grid = createEmptyGrid(), uses = {};
  let placed = 0;
  for (const word of wordsList) {
    for (let attempt = 0; attempt < 100; attempt++) {
      const r = Math.floor(Math.random() * gridHeight), c = Math.floor(Math.random() * gridWidth);
      const dir = directions[Math.floor(Math.random() * directions.length)];
      if (!canPlaceWord(word, r, c, dir, grid)) continue;
      placeWord(word, r, c, dir, grid);
      for (let i = 0; i < word.length; i++) {
        const cell = (r + i * dir.dr) * gridWidth + c + i * dir.dc;
        uses[cell] = (uses[cell] || 0) + 1;
      }
      placed++;
      break;
    }
  }
  return { placed, covered: Object.keys(uses).length, shared: Object.values(uses).some(n => n > 1) };
};`);
const histogram = {};
let covered = 0, most = 0, shared = 0;
for (let i = 0; i < RUNS; i++) {
  const t = context.trial();
  histogram[t.placed] = (histogram[t.placed] || 0) + 1;
  covered += t.covered; most = Math.max(most, t.covered); shared += t.shared;
}
console.log(`Strands_2.html over ${RUNS} grids`);
for (const [n, count] of Object.entries(histogram)) console.log(`  ${n} of 7 words placed: ${(count / RUNS * 100).toFixed(1)}%`);
console.log(`  cells holding a real word: mean ${(covered / RUNS).toFixed(1)}, most ${most}, of 48`);
console.log(`  grids where words share a letter: ${(shared / RUNS * 100).toFixed(1)}%`);
