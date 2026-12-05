"""Geometry & grids family: 2D grid pathfinding, shaded unit area, and mirror symmetry."""
from collections import deque
import hashlib
import json
import random

import networkx as nx
from PIL import Image, ImageDraw, ImageFont
from . import draw_wrapped_text

GRID_VERSIONS = {
    "grid-path": "grid-path-v1",
    "grid-area": "grid-area-v1",
    "grid-symmetry": "grid-sym-v1",
}

GRID_ASSUMPTIONS = {
    "grid-path": "Move only horizontally or vertically (no diagonals) through white open tiles from S to G. Dark tiles are blocked walls.",
    "grid-area": "Count every shaded blue unit square inside the contiguous region.",
    "grid-symmetry": "The grid reflects left-to-right across the vertical dashed mirror line. Match the color of the mirrored cell.",
}

COLORS = {
    "Blue": "#356594",
    "Amber": "#c97a16",
    "Teal": "#25736e",
    "Coral": "#b84a39",
}
INK = "#252a30"
MUTED = "#64748b"
WALL = "#334155"
BORDER = "#cbd5e1"
PROOF = "#16824a"

WIDTH, HEIGHT = 760, 520


def font(size=18):
    return ImageFont.load_default(size=size)


def _generate_grid_path(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GRID_VERSIONS["grid-path"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    size = {"easy": 4, "medium": 5, "hard": 6}[difficulty]
    reachable = (index + hashlib.sha256(seed.encode()).digest()[0]) % 2 == 0

    start = (rng.randrange(size), 0)
    goal = (rng.randrange(size), size - 1)
    # Build monotone path from start to goal
    r, c = start
    path_cells = {(r, c)}
    while (r, c) != goal:
        moves = []
        if c < goal[1]:
            moves.append((r, c + 1))
        if r != goal[0]:
            moves.append((r + (1 if goal[0] > r else -1), c))
        r, c = rng.choice(moves)
        path_cells.add((r, c))

    walls = set()
    cut_col = rng.randrange(1, size - 1)
    for rr in range(size):
        for cc in range(size):
            if (rr, cc) in (start, goal):
                continue
            if reachable:
                if (rr, cc) not in path_cells and rng.random() < 0.36:
                    walls.add((rr, cc))
            else:
                if cc == cut_col or rng.random() < 0.28:
                    walls.add((rr, cc))

    return dict(
        family="geometry-grids",
        questionType="grid-path",
        width=WIDTH,
        height=HEIGHT,
        size=size,
        start=list(start),
        goal=list(goal),
        walls=[list(w) for w in sorted(walls)],
        question="Can you reach G from S using only horizontal or vertical steps through white open tiles?",
    )


def _generate_grid_area(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GRID_VERSIONS["grid-area"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    size = {"easy": 5, "medium": 6, "hard": 7}[difficulty]
    target_area = rng.randint(size + 1, size * size // 2 + 2)

    # Grow a 4-connected polyomino deterministically.
    r0, c0 = rng.randrange(size), rng.randrange(size)
    shaded = {(r0, c0)}
    while len(shaded) < target_area:
        frontier = []
        for r, c in shaded:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < size and 0 <= nc < size and (nr, nc) not in shaded:
                    frontier.append((nr, nc))
        shaded.add(rng.choice(sorted(frontier)))

    return dict(
        family="geometry-grids",
        questionType="grid-area",
        width=WIDTH,
        height=HEIGHT,
        size=size,
        shaded=[list(cell) for cell in sorted(shaded)],
        question="How many shaded blue unit squares make up the colored region?",
    )


def _generate_grid_symmetry(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GRID_VERSIONS["grid-symmetry"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    size = {"easy": 4, "medium": 6, "hard": 6}[difficulty]
    color_names = list(COLORS.keys())
    matrix = [[None for _ in range(size)] for _ in range(size)]
    for r in range(size):
        for c in range(size // 2):
            col = rng.choice(color_names)
            matrix[r][c] = col
            matrix[r][size - 1 - c] = col
    mr, mc = rng.randrange(size), rng.randrange(size)
    answer_color = matrix[mr][mc]
    matrix[mr][mc] = "?"
    return dict(
        family="geometry-grids",
        questionType="grid-symmetry",
        width=WIDTH,
        height=HEIGHT,
        size=size,
        matrix=matrix,
        missing=[mr, mc],
        expectedMirrorColor=answer_color,
        question="Which color must replace '?' to make the grid symmetric across the vertical dashed mirror line?",
    )


def generate_grid_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "grid-path":
        return _generate_grid_path(seed, difficulty, index, attempt)
    if question_type == "grid-area":
        return _generate_grid_area(seed, difficulty, index, attempt)
    if question_type == "grid-symmetry":
        return _generate_grid_symmetry(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported grid question type: {question_type}")


def generate_grid_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            spec = generate_grid_spec(seed, difficulty, question_type, index, attempt)
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct grid specs within retry limit.")
    return result


def _primary_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    n = spec["size"]
    if qtype == "grid-path":
        walls = {tuple(w) for w in spec["walls"]}
        g = nx.grid_2d_graph(n, n)
        g.remove_nodes_from(walls)
        s, t = tuple(spec["start"]), tuple(spec["goal"])
        ok = s in g and t in g and nx.has_path(g, s, t)
        path = [list(p) for p in nx.shortest_path(g, s, t)] if ok else []
        return {"answerText": "Yes" if ok else "No", "reachable": ok, "path": path}
    if qtype == "grid-area":
        cells = {tuple(c) for c in spec["shaded"]}
        return {"answerText": str(len(cells)), "area": len(cells)}
    if qtype == "grid-symmetry":
        mr, mc = spec["missing"]
        mirror_col = spec["matrix"][mr][n - 1 - mc]
        return {"answerText": mirror_col}
    raise ValueError(f"Unsupported type: {qtype}")


def _independent_eval(saved: dict) -> dict:
    qtype = saved["questionType"]
    n = saved["size"]
    if qtype == "grid-path":
        walls = {tuple(w) for w in saved["walls"]}
        s, t = tuple(saved["start"]), tuple(saved["goal"])
        q = deque([s])
        visited = {s}
        while q:
            r, c = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < n and 0 <= nc < n and (nr, nc) not in walls and (nr, nc) not in visited:
                    visited.add((nr, nc))
                    q.append((nr, nc))
        return {"answerText": "Yes" if t in visited else "No", "visited": [list(v) for v in sorted(visited)], "ok": True}
    if qtype == "grid-area":
        # Verify 4-connectedness + independent count
        cells = [tuple(c) for c in saved["shaded"]]
        cell_set = set(cells)
        q = deque([cells[0]])
        seen = {cells[0]}
        while q:
            r, c = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if (r + dr, c + dc) in cell_set and (r + dr, c + dc) not in seen:
                    seen.add((r + dr, c + dc))
                    q.append((r + dr, c + dc))
        return {"answerText": str(len(cell_set)), "ok": len(seen) == len(cell_set)}
    if qtype == "grid-symmetry":
        mat = saved["matrix"]
        mr, mc = saved["missing"]
        ok = True
        for r in range(n):
            for c in range(n // 2):
                a, b = mat[r][c], mat[r][n - 1 - c]
                if a != "?" and b != "?" and a != b:
                    ok = False
        ans = mat[mr][n - 1 - mc]
        return {"answerText": ans if ok and ans != "?" else "", "ok": ok and ans != "?"}
    raise ValueError(f"Unsupported type: {qtype}")


def verify_grid_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    primary = _primary_eval(spec)
    independent = _independent_eval(spec)
    agreed = bool(independent["ok"] and primary["answerText"] == independent["answerText"])
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "NetworkX / Grid model",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent BFS / symmetry checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"grid-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Grid verifiers disagreed.")
    return evidence


def check_grid_layout(spec: dict) -> dict:
    errors = []
    n = spec.get("size", 0)
    if not 4 <= n <= 7:
        errors.append("Grid size must be between 4 and 7.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "grid-layout-v1",
        "constraints": ["unit square cells", "clear S/G or ? markers", "embedded legend", "diagram bounds"],
        "gridSize": n,
    }


def _grid_geometry(n: int):
    board = 330
    cell = board / n
    left = (WIDTH - board) / 2
    top = 112
    return left, top, cell, board


def _draw_grid_base(spec: dict):
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    titles = {
        "grid-path": "2D Grid Navigation",
        "grid-area": "Unit Square Area Grid",
        "grid-symmetry": "Mirror Symmetry Matrix",
    }
    draw.text((35, 18), titles[spec["questionType"]], font=font(24), fill=INK)
    draw_wrapped_text(draw, 35, 50, spec["question"], font(16), MUTED, WIDTH - 70)
    n = spec["size"]
    left, top, cell, board = _grid_geometry(n)
    qtype = spec["questionType"]

    if qtype == "grid-path":
        walls = {tuple(w) for w in spec["walls"]}
        s, g = tuple(spec["start"]), tuple(spec["goal"])
        for r in range(n):
            for c in range(n):
                x1, y1 = left + c * cell, top + r * cell
                x2, y2 = x1 + cell, y1 + cell
                fill = WALL if (r, c) in walls else "#e8f1fa" if (r, c) == s else "#e6f2ef" if (r, c) == g else "white"
                draw.rectangle((x1, y1, x2, y2), fill=fill, outline=BORDER, width=2)
                if (r, c) == s:
                    draw.text(((x1 + x2) / 2, (y1 + y2) / 2), "S", font=font(22), fill="#2a537a", anchor="mm")
                elif (r, c) == g:
                    draw.text(((x1 + x2) / 2, (y1 + y2) / 2), "G", font=font(22), fill="#1f5f46", anchor="mm")
        draw.rectangle((left, top, left + board, top + board), outline=INK, width=2)
        ly = HEIGHT - 32
        draw.rectangle((35, ly - 9, 53, ly + 9), fill=WALL, outline=INK)
        draw.text((62, ly), "Blocked wall", font=font(15), fill=INK, anchor="lm")
        draw.rectangle((195, ly - 9, 213, ly + 9), fill="white", outline=INK)
        draw.text((222, ly), "Open tile", font=font(15), fill=INK, anchor="lm")

    elif qtype == "grid-area":
        shaded = {tuple(c) for c in spec["shaded"]}
        for r in range(n):
            for c in range(n):
                x1, y1 = left + c * cell, top + r * cell
                x2, y2 = x1 + cell, y1 + cell
                draw.rectangle((x1, y1, x2, y2), fill=COLORS["Blue"] if (r, c) in shaded else "white", outline=BORDER, width=2)
        draw.rectangle((left, top, left + board, top + board), outline=INK, width=2)

    else:
        mat = spec["matrix"]
        for r in range(n):
            for c in range(n):
                x1, y1 = left + c * cell, top + r * cell
                x2, y2 = x1 + cell, y1 + cell
                val = mat[r][c]
                fill = "#f8f7f3" if val == "?" else COLORS[val]
                draw.rectangle((x1, y1, x2, y2), fill=fill, outline=BORDER, width=2)
                if val == "?":
                    draw.text(((x1 + x2) / 2, (y1 + y2) / 2), "?", font=font(24), fill=INK, anchor="mm")
        draw.rectangle((left, top, left + board, top + board), outline=INK, width=2)
        mx = left + board / 2
        for y in range(int(top) - 10, int(top + board) + 12, 16):
            draw.line((mx, y, mx, min(y + 9, int(top + board) + 12)), fill=INK, width=3)
        lx = 35
        ly = HEIGHT - 30
        for name, hex_c in COLORS.items():
            draw.rectangle((lx, ly - 8, lx + 16, ly + 8), fill=hex_c, outline=INK)
            draw.text((lx + 22, ly), name, font=font(14), fill=INK, anchor="lm")
            lx += 82

    return image, draw


def render_grid_question(spec: dict, path) -> None:
    clean = {k: spec[k] for k in spec if k != "expectedMirrorColor"}
    image, _ = _draw_grid_base(clean)
    image.save(path, format="PNG")


def render_grid_explanation(spec: dict, evidence: dict, path) -> None:
    image, draw = _draw_grid_base(spec)
    n = spec["size"]
    left, top, cell, _ = _grid_geometry(n)
    qtype = spec["questionType"]

    if qtype == "grid-path":
        if evidence["primary"]["reachable"]:
            pts = [
                (left + c * cell + cell / 2, top + r * cell + cell / 2)
                for r, c in evidence["primary"]["path"]
            ]
            draw.line(pts, fill=PROOF, width=6)
        else:
            for r, c in evidence["independent"]["visited"]:
                x1, y1 = left + c * cell + 5, top + r * cell + 5
                draw.rectangle((x1, y1, x1 + cell - 10, y1 + cell - 10), outline=PROOF, width=3)
        caption = f"Answer: {evidence['primaryAnswer']}"
    elif qtype == "grid-area":
        for r, c in spec["shaded"]:
            x1, y1 = left + c * cell + 4, top + r * cell + 4
            draw.rectangle((x1, y1, x1 + cell - 8, y1 + cell - 8), outline=PROOF, width=3)
        caption = f"Answer: {evidence['primaryAnswer']} unit squares"
    else:
        mr, mc = spec["missing"]
        x1, y1 = left + mc * cell, top + mr * cell
        draw.rectangle((x1 + 3, y1 + 3, x1 + cell - 3, y1 + cell - 3), fill=COLORS[evidence["primaryAnswer"]], outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']}"

    draw.text((WIDTH - 35, HEIGHT - 30), caption, font=font(17), fill=PROOF, anchor="rm")
    image.save(path, format="PNG")
