"""themes.json -> puzzle data embedded in index.html. Usage: python3 generate.py [seed]

Each grid is an exact partition of 8x6 into the theme words plus a spangram that
touches two opposite sides. No path crosses itself or another, and every theme word
can be traced in exactly one set of cells, so the solution is unique.
"""
import json, os, random, re, sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

ROWS, COLS, N = 8, 6, 48
HERE = Path(__file__).parent
ADJ = [[r2 * COLS + c2
        for r2 in range(max(0, r - 1), min(ROWS, r + 2))
        for c2 in range(max(0, c - 1), min(COLS, c + 2)) if (r2, c2) != (r, c)]
       for r in range(ROWS) for c in range(COLS)]


def block(a, b):
    """2x2 block a diagonal step passes through; None for orthogonal steps."""
    (r1, c1), (r2, c2) = divmod(a, COLS), divmod(b, COLS)
    return (min(r1, r2), min(c1, c2)) if r1 != r2 and c1 != c2 else None


def random_path(start, length, free, diags):
    """Random non-crossing path through start, grown from both ends."""
    path, used, mine = [start], {start}, set()
    while len(path) < length:
        opts = [(end, n) for end in (0, -1) for n in ADJ[path[end]]
                if n in free and n not in used
                and ((b := block(path[end], n)) is None or (b not in diags and b not in mine))]
        if not opts:
            return None
        end, n = random.choice(opts)
        b = block(path[end], n)
        if b:
            mine.add(b)
        path.insert(0, n) if end == 0 else path.append(n)
        used.add(n)
    if random.random() < 0.5:
        path.reverse()
    return path, mine


def spans(path):
    rows, cols = {p // COLS for p in path}, {p % COLS for p in path}
    return {0, ROWS - 1} <= rows or {0, COLS - 1} <= cols


def fillable(free, lengths):
    """Every connected region's size must be a sum of some remaining word lengths."""
    sums = {0}
    for n in lengths:
        sums |= {s + n for s in sums}
    left = set(free)
    while left:
        stack, size = [left.pop()], 0
        while stack:
            size += 1
            for n in ADJ[stack.pop()]:
                if n in left:
                    left.remove(n)
                    stack.append(n)
        if size not in sums:
            return False
    return True


def fill(words, free, diags, budget):
    if not words:
        return {}
    tight = min(free, key=lambda c: (sum(n in free for n in ADJ[c]), random.random()))
    for _ in range(12):
        budget[0] -= 1
        if budget[0] < 0:
            return None
        w = random.choice(words)
        got = random_path(tight, len(w), free, diags)
        if not got:
            continue
        path, mine = got
        rest = [x for x in words if x != w]
        if not fillable(free - set(path), [len(x) for x in rest]):
            continue
        sub = fill(rest, free - set(path), diags | mine, budget)
        if sub is not None:
            return {w: path, **sub}
    return None


def tile(spangram, words):
    while True:
        got = random_path(random.randrange(N), len(spangram), set(range(N)), set())
        if not got or not spans(got[0]):
            continue
        free = set(range(N)) - set(got[0])
        if fillable(free, [len(w) for w in words]):
            sub = fill(words, free, got[1], [400])
            if sub is not None:
                return {spangram: got[0], **sub}


def placements(word, grid):
    """Distinct cell sets that spell word."""
    found = set()

    def walk(path):
        if len(path) == len(word):
            found.add(frozenset(path))
            return
        for n in ADJ[path[-1]]:
            if grid[n] == word[len(path)] and n not in path:
                walk(path + [n])
    for i in range(N):
        if grid[i] == word[0]:
            walk([i])
    return found


def turns(path):
    steps = [b - a for a, b in zip(path, path[1:])]
    return sum(x != y for x, y in zip(steps, steps[1:]))


def verify(p):
    """Checks the emitted puzzle from scratch, not trusting the generator."""
    grid, sol = p["grid"], p["solution"]
    assert len(grid) == N
    assert sorted(c for path in sol.values() for c in path) == list(range(N)), "not an exact cover"
    diags = [b for path in sol.values() for x, y in zip(path, path[1:]) if (b := block(x, y))]
    assert len(diags) == len(set(diags)), "paths cross"
    for w, path in sol.items():
        assert "".join(grid[c] for c in path) == w and len(w) >= 4, w
        assert all(max(abs(a // COLS - b // COLS), abs(a % COLS - b % COLS)) == 1
                   for a, b in zip(path, path[1:])), f"{w} not contiguous"
        assert placements(w, grid) == {frozenset(path)}, f"{w} ambiguous"
    assert spans(sol[p["spangram"]]), "spangram does not span"


def load_trie():
    """System dictionary plus regular inflections (web2 omits plurals and tenses)."""
    base = {w for w in Path("/usr/share/dict/words").read_text().split()
            if w.isalpha() and w.islower() and 3 <= len(w) <= 12}
    words = set(base)
    for w in base:
        if w.endswith("e"):
            words |= {w + "s", w + "d", w + "r", w[:-1] + "ing"}
        elif w.endswith("y") and w[-2] not in "aeiou":
            words |= {w[:-1] + "ies", w[:-1] + "ied", w + "ing"}
        elif w.endswith(("s", "x", "z", "ch", "sh")):
            words |= {w + "es", w + "ed", w + "ing"}
        else:
            words |= {w + "s", w + "ed", w + "ing"}
            if w[-1] not in "aeiouwy" and w[-2] in "aeiou" and w[-3] not in "aeiou":
                words |= {w + w[-1] + "ed", w + w[-1] + "ing"}
    trie = {}
    for w in words:
        if len(w) >= 4:
            node = trie
            for ch in w.upper():
                node = node.setdefault(ch, {})
            node["$"] = True
    return trie


def dictionary_words(grid, trie):
    out = set()

    def walk(cell, node, used, s):
        node = node.get(grid[cell])
        if node is None:
            return
        s += grid[cell]
        if "$" in node:
            out.add(s)
        for n in ADJ[cell]:
            if n not in used:
                walk(n, node, used | {n}, s)
    for i in range(N):
        walk(i, trie, {i}, "")
    return out


def make(theme, seed, want=25):
    random.seed(f"{seed}-{theme['spangram']}")  # adding a theme leaves other grids unchanged
    span, pool = theme["spangram"], theme["pool"]
    sets = [c for k in range(5, 9) for c in combinations(pool, k)
            if sum(map(len, c)) == N - len(span)]
    if not sets:
        raise SystemExit(f"{span}: no 5-8 words from the pool add up to {N - len(span)} letters")
    best, good = None, 0
    for _ in range(5000):
        words = list(random.choice(sets))
        sol = tile(span, words)
        grid = [""] * N
        for w, path in sol.items():
            for ch, c in zip(w, path):
                grid[c] = ch
        if any(len(placements(w, grid)) != 1 for w in sol):
            continue
        if any(placements(w, grid) for w in pool if w not in words):
            continue
        # Judge a grid by its straightest word, then by overall windiness.
        bends = [turns(p) / (len(p) - 2) for p in sol.values()]
        score = (min(min(bends), 0.5), sum(bends) / len(bends))
        if best is None or score > best[0]:
            best = score, grid, sol
        good += 1
        if good == want:
            break
    if best is None:
        raise SystemExit(f"{span}: no unambiguous grid found")
    _, grid, sol = best
    p = {"clue": theme["clue"], "spangram": span, "grid": "".join(grid), "solution": sol,
         "extra": sorted(dictionary_words(grid, load_trie()) - set(sol))}
    verify(p)
    return p


if __name__ == "__main__":  # required: worker processes re-import this file
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
    themes = json.loads((HERE / "themes.json").read_text())
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        puzzles = list(pool.map(make, themes, [seed] * len(themes)))
    for p in puzzles:
        print(f"\n{p['clue']} | {p['spangram']} | "
              f"{', '.join(w for w in p['solution'] if w != p['spangram'])} | {len(p['extra'])} hint words")
        for r in range(ROWS):
            print("  " + " ".join(p["grid"][r * COLS:(r + 1) * COLS]))
    page = HERE / "index.html"
    data = "const PUZZLES = " + json.dumps(puzzles, separators=(",", ":")) + ";"
    html, n = re.subn(r"^const PUZZLES = .*$", lambda _: data, page.read_text(), flags=re.M)
    if n != 1:
        raise SystemExit("index.html must contain exactly one 'const PUZZLES = ' line")
    page.write_text(html)
    print(f"\n{len(puzzles)} puzzles verified -> index.html")
