# Strands

A homemade version of the NYT game Strands, attempted twice: in February 2025 with a GPT model, and in December 2026 with Claude Opus 5.6. The 2025 attempt never produced a valid grid. The 2026 one has 15 playable puzzles.

## Play

Open `index.html` in a browser. It is one self-contained file with no server or install.

- Drag across letters, or tap them one by one and tap the last letter again to submit.
- Blue is a theme word. Yellow is the spangram, which names the theme and touches two opposite sides.
- Three other valid words of four or more letters earn a hint. The first hint circles a word's letters; a second shows their order.

## Why the grid is hard

A Strands grid is not a word search. In a word search, words go in anywhere and random letters fill the gaps. In Strands there are no gaps:

- The board is 48 letters, 6 wide and 8 tall.
- The theme words and spangram use every letter exactly once.
- Words can bend in any of 8 directions at every letter.
- The spangram must reach two opposite sides.

So the word lengths must add up to exactly 48, and the paths must fit together like a jigsaw. One badly placed word can strand a pocket of letters that nothing fits.

## The two approaches

| | 2025: GPT | 2026: Claude Opus 5.6 |
|---|---|---|
| Files | `Strands.html`, `Strands_2.html` | `generate.py`, `themes.json`, `index.html` |
| Word shape | Straight lines, 4 directions | Paths that can turn at every letter, 8 directions |
| Word lengths | Never checked against the grid | Only sets adding up to 48 are used |
| Filling the grid | v1 requires a full grid; v2 fills gaps with random letters | Exact fill, no filler |
| Shared letters | Allowed when letters match | Never |
| Spangram | None | Always, touching opposite sides |
| Unique solution | Not checked | Each theme word can be traced in one place only |
| When it fails | Error message (v1) or silently missing words (v2) | Backtracks and retries; a bad grid is never written |
| Word list | Shown to the player | Hidden; the player gets a clue |
| Result | No valid grid | 15 of 15 valid |

### 2025, version 1: `Strands.html`

This one had the right goal. It backtracks through word positions and only accepts a completely full grid. But it cannot succeed, for reasons visible before running it:

- Words only go in straight lines on a board 8 wide and 6 tall, so nothing longer than 8 letters fits. Five of its seven words are longer, up to `SILICONVALLEY` at 13.
- The words total 75 letters for 48 cells.
- The fallback list is closer at 49 letters, but `RIVERSIDE` (9) and `SACRAMENTO` (10) still cannot fit.

It shows "Unable to generate a valid grid. Please refresh to try again." every time. Refreshing cannot help, because nothing in it is random.

### 2025, version 2: `Strands_2.html`

This one always shows a grid, because it dropped the requirement that made version 1 fail. It tries 100 random straight placements per word, skips any word that does not fit, and fills the rest with random letters. That makes it a word search with missing words.

- `Chocolate` (9) and `Indulgence` (10) can never be placed, but are still listed as words to find.
- Theme words keep their lowercase letters while the filler is uppercase, so the answers stand out.
- There is no spangram, hint or win state.

Measured over 20,000 generated grids with `node measure_2025.js`:

| | Result |
|---|---|
| Grids with all 7 words | 0% |
| Grids with 5 words, the most possible | about 77% |
| Cells holding a real word | about 32 of 48 on average, 34 at best |
| Grids where words share a letter | about 5% |

At least 14 of the 48 letters are always random filler.

### 2026: `generate.py`

The model does not write out grids. It wrote the themes and a search program, and the program builds the grids:

1. **Pick words that fit.** Each theme has a spangram and a pool of about 10 words. Only sets of 5 to 8 words that total exactly 48 letters with the spangram are considered.
2. **Place the spangram.** Random winding paths are tried until one touches two opposite sides.
3. **Fill the rest.** The program takes the empty cell with the fewest open neighbours and runs a word through it. Hard corners get filled first, while there is still room.
4. **Drop dead ends early.** After each word, every remaining pocket must have a size that some of the remaining words add up to. If not, it backtracks.
5. **Reject ambiguous grids.** A grid is thrown out if a theme word can be traced in a second place, or if an unused word from the pool appears by accident.
6. **Keep the windiest.** Up to 25 good grids are made per theme, and the one with the least straight words wins.
7. **Verify.** Each finished puzzle is checked again from scratch before it is saved.

Across the 15 puzzles there are 105 words. None is straight, and they turn 4.4 times on average. A separate brute-force checker also passed all 15, and all 15 were solved through the page with scripted input.

## What made the difference

**Working out the problem first.** The 2025 code treats Strands as a word search with stricter rules. The 2026 code treats it as an exact-fill puzzle. Most of the improvement follows from that; the algorithm is ordinary backtracking and would have run fine in 2025.

**Arithmetic.** Adding up the word lengths would have ruled out all three 2025 word lists: 75, 49 and 53 letters for 48 cells.

**Responding to failure.** Version 1 failed, and version 2 removed the check instead of fixing the cause. The 2026 version keeps the rules strict and searches until they are met.

**Running the code.** In 2026 the model could run its code, test it and play the result in a browser. That caught real mistakes: the first page kept its puzzles in a separate file that failed to load in the preview browser, and hint lines were drawn through the letters.

## How fair is this comparison?

Not very. It is one project tried twice, not a benchmark.

- **The 2025 model is a guess.** It was a GPT model, probably GPT-4o or earlier judging by the February 2025 file dates. The files do not record which.
- **The setups differed.** The 2026 model worked as an agent with a terminal and a browser. The 2025 code appears to come from a chat, and those prompts are not saved here.
- **The rules may not have reached the 2025 model.** `Grid generation.docx` asks for an 8x6 grid, no shared letters and no duplicates. It shows words bending and filling the whole board, but only in a coloured diagram, and it never mentions a spangram. It is dated 7 February 2025, after version 1, and nothing records whether the model saw it. The 2026 model had the 2025 files to learn from and already knew the game's rules.
- **Opus wrote this README**, including the assessment of its own work. The 2025 numbers can be checked with `measure_2025.js`.

## Known limits of the 2026 version

- Hint words come from the macOS dictionary plus automatic endings such as -s and -ed. Some obscure words and a few non-words count, so hints are easier to earn than in the NYT game.
- Themes are written by hand, so there are 15 puzzles, not a new one every day.
- It has not been tested on a physical phone.

## Add a puzzle

Add a clue, a spangram and about 10 words to `themes.json`:

```json
{"clue": "Raising the bar", "spangram": "CHOCOLATE", "pool": ["CARAMEL", "NOUGAT", "TRUFFLE", "WAFER"]}
```

(Shortened here; a real pool needs enough words for some set to reach 48 letters.) Then run:

```bash
python3 generate.py
```

This needs macOS or another system with `/usr/share/dict/words`, and takes about 45 seconds. It updates `index.html` and leaves existing puzzles as they are. For a different set of grids, pass a seed: `python3 generate.py 7`.

## Files

| File | What it is |
|---|---|
| `index.html` | The 2026 game, with puzzles embedded |
| `generate.py` | Builds and checks the grids |
| `themes.json` | Clues, spangrams and word pools |
| `measure_2025.js` | Runs the 2025 code and reports how its grids turn out |
| `Strands.html`, `Strands_2.html` | The 2025 attempts, unchanged |
| `Grid generation.docx` | The rules written for the 2025 attempt |
