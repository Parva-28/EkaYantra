"""Object-scenes family: counting, occlusion order, and relative-position reasoning."""
import hashlib
import json
from itertools import combinations
import math
import random

from PIL import Image, ImageDraw, ImageFont

SCENE_GENERATOR_VERSIONS = {
    "counting": "scene-counting-v1",
    "occlusion": "scene-occlusion-v1",
    "relative-position": "scene-relative-v1",
}

SCENE_ASSUMPTIONS = {
    "counting": "All objects are drawn with clear separation and solid borders. Count only items matching both the requested color and shape.",
    "occlusion": "Objects overlap on a 2D plane with dark outlines. An object is in front (on top) if none of its area is covered by another object.",
    "relative-position": "Compare object centers along the requested direction (left, right, top, or bottom). A clear spatial margin separates the winning object.",
}

COLORS = {
    "Blue": "#2c6496",
    "Amber": "#c97a16",
    "Teal": "#25736e",
    "Coral": "#b84a39",
}
SHAPES = ("circle", "square", "triangle", "diamond")
INK = "#252a30"
MUTED = "#64748b"
GRID = "#ece8df"
PROOF = "#16824a"

WIDTH, HEIGHT = 760, 500


def font(size=18):
    return ImageFont.load_default(size=size)


def _generate_counting(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = SCENE_GENERATOR_VERSIONS["counting"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))

    cols, rows = {"easy": (3, 2), "medium": (3, 3), "hard": (4, 3)}[difficulty]
    total_slots = cols * rows
    target_color = rng.choice(list(COLORS.keys()))
    target_shape = rng.choice(SHAPES)
    target_count = rng.randint(1, max(2, total_slots // 2))

    # Build exact target objects + non-matching distractors.
    specs = [(target_color, target_shape)] * target_count
    distractors = [(c, s) for c in COLORS for s in SHAPES if not (c == target_color and s == target_shape)]
    while len(specs) < total_slots:
        specs.append(rng.choice(distractors))
    rng.shuffle(specs)

    cell_w = (WIDTH - 120) / cols
    cell_h = (HEIGHT - 190) / rows
    objects = []
    for idx, (color, shape) in enumerate(specs):
        r, c = divmod(idx, cols)
        cx = int(60 + c * cell_w + cell_w / 2 + rng.randint(-12, 12))
        cy = int(125 + r * cell_h + cell_h / 2 + rng.randint(-8, 8))
        size = rng.randint(48, 60)
        objects.append(
            dict(
                id=f"obj-{idx + 1}",
                color=color,
                shape=shape,
                x=cx,
                y=cy,
                size=size,
                zIndex=idx,
            )
        )

    return dict(
        family="object-scenes",
        questionType="counting",
        width=WIDTH,
        height=HEIGHT,
        targetColor=target_color,
        targetShape=target_shape,
        question=f"How many {target_color.lower()} {target_shape}s appear in the scene?",
        objects=objects,
    )


def _generate_occlusion(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = SCENE_GENERATOR_VERSIONS["occlusion"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))

    total_objs = {"easy": 3, "medium": 4, "hard": 5}[difficulty]
    all_pairs = [(c, s) for c in COLORS for s in SHAPES]
    rng.shuffle(all_pairs)
    chosen = all_pairs[:total_objs]

    # Build a clear overlapping cluster of 3 objects (or total_objs) near the center, plus optional separated items.
    stack_count = min(3, total_objs)
    cx, cy = WIDTH // 2 + rng.randint(-30, 30), 275 + rng.randint(-15, 15)
    offsets = [(-44, -22), (0, 12), (42, -16)]
    rng.shuffle(offsets)

    objects = []
    for i in range(stack_count):
        color, shape = chosen[i]
        ox, oy = offsets[i]
        objects.append(
            dict(
                id=f"obj-{i + 1}",
                color=color,
                shape=shape,
                x=cx + ox,
                y=cy + oy,
                size=102,
                zIndex=i,
            )
        )

    # Place remaining distractors far away on the sides with zero overlap.
    side_positions = [(125, 195), (WIDTH - 125, 345), (125, 345), (WIDTH - 125, 195)]
    for i in range(stack_count, total_objs):
        color, shape = chosen[i]
        sx, sy = side_positions[i - stack_count]
        objects.append(
            dict(
                id=f"obj-{i + 1}",
                color=color,
                shape=shape,
                x=sx,
                y=sy,
                size=74,
                zIndex=0,
            )
        )

    return dict(
        family="object-scenes",
        questionType="occlusion",
        width=WIDTH,
        height=HEIGHT,
        question="Which overlapping shape is completely on top (in front of the others)?",
        objects=objects,
    )


def _generate_relative_position(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = SCENE_GENERATOR_VERSIONS["relative-position"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))

    count = {"easy": 4, "medium": 6, "hard": 8}[difficulty]
    direction = ("left", "right", "top", "bottom")[(index + rng.randrange(4)) % 4]
    all_pairs = [(c, s) for c in COLORS for s in SHAPES]
    rng.shuffle(all_pairs)
    chosen = all_pairs[:count]

    # Sample non-overlapping coordinates while reserving a clear >= 85px lead for the extremal winner.
    objects = []
    winner_pos = {
        "left": (95, rng.randint(155, 375)),
        "right": (WIDTH - 95, rng.randint(155, 375)),
        "top": (rng.randint(135, WIDTH - 135), 140),
        "bottom": (rng.randint(135, WIDTH - 135), HEIGHT - 105),
    }[direction]
    objects.append(
        dict(
            id="obj-1",
            color=chosen[0][0],
            shape=chosen[0][1],
            x=winner_pos[0],
            y=winner_pos[1],
            size=60,
            zIndex=0,
        )
    )

    x_bounds = (
        (215, WIDTH - 95) if direction == "left" else (95, WIDTH - 215) if direction == "right" else (95, WIDTH - 95)
    )
    y_bounds = (
        (240, HEIGHT - 105) if direction == "top" else (140, HEIGHT - 205) if direction == "bottom" else (140, HEIGHT - 105)
    )

    for i in range(1, count):
        for _ in range(150):
            cx = rng.randint(*x_bounds)
            cy = rng.randint(*y_bounds)
            if all(abs(cx - o["x"]) >= 96 or abs(cy - o["y"]) >= 86 for o in objects):
                objects.append(
                    dict(
                        id=f"obj-{i + 1}",
                        color=chosen[i][0],
                        shape=chosen[i][1],
                        x=cx,
                        y=cy,
                        size=60,
                        zIndex=i,
                    )
                )
                break
        else:
            raise ValueError("Failed to place non-overlapping objects.")

    rng.shuffle(objects)
    return dict(
        family="object-scenes",
        questionType="relative-position",
        width=WIDTH,
        height=HEIGHT,
        direction=direction,
        question=f"Which object is positioned farthest to the {direction}?",
        objects=objects,
    )


def generate_scene_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "counting":
        return _generate_counting(seed, difficulty, index, attempt)
    if question_type == "occlusion":
        return _generate_occlusion(seed, difficulty, index, attempt)
    if question_type == "relative-position":
        return _generate_relative_position(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported scene question type: {question_type}")


def generate_scene_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            try:
                spec = generate_scene_spec(seed, difficulty, question_type, index, attempt)
            except ValueError:
                continue
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct scene layouts within the retry limit.")
    return result


def _bbox(obj: dict) -> tuple[float, float, float, float]:
    half = obj["size"] / 2.0
    return (obj["x"] - half, obj["y"] - half, obj["x"] + half, obj["y"] + half)


def _overlap_area(a: dict, b: dict) -> float:
    ax1, ay1, ax2, ay2 = _bbox(a)
    bx1, by1, bx2, by2 = _bbox(b)
    ix = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0.0, min(ay2, by2) - max(ay1, by1))
    return ix * iy


def _primary_scene_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    objs = spec["objects"]
    if qtype == "counting":
        matched = [o["id"] for o in objs if o["color"] == spec["targetColor"] and o["shape"] == spec["targetShape"]]
        return {"answerText": str(len(matched)), "count": len(matched), "matchedIds": matched}
    if qtype == "occlusion":
        overlapping_top = []
        for a in objs:
            touches = [b for b in objs if b["id"] != a["id"] and _overlap_area(a, b) >= 400]
            if not touches:
                continue
            covered_by = [b for b in touches if b["zIndex"] > a["zIndex"]]
            if not covered_by:
                overlapping_top.append(a)
        if len(overlapping_top) != 1:
            raise ValueError("Occlusion scene must have a single unobstructed overlapping top object.")
        top = overlapping_top[0]
        return {"answerText": f"{top['color']} {top['shape'].capitalize()}", "topId": top["id"]}
    if qtype == "relative-position":
        d = spec["direction"]
        key_fn = {
            "left": lambda o: o["x"],
            "right": lambda o: -o["x"],
            "top": lambda o: o["y"],
            "bottom": lambda o: -o["y"],
        }[d]
        ordered = sorted(objs, key=key_fn)
        margin = abs(key_fn(ordered[1]) - key_fn(ordered[0]))
        if margin < 70:
            raise ValueError("Relative-position winner does not have >= 70px margin.")
        win = ordered[0]
        return {"answerText": f"{win['color']} {win['shape'].capitalize()}", "winnerId": win["id"], "marginPx": margin}
    raise ValueError(f"Unsupported scene question type: {qtype}")


def _independent_scene_eval(saved_spec: dict) -> dict:
    qtype = saved_spec["questionType"]
    objs = saved_spec["objects"]
    if qtype == "counting":
        count = 0
        for item in objs:
            if item["color"] == saved_spec["targetColor"] and item["shape"] == saved_spec["targetShape"]:
                count += 1
        return {"answerText": str(count), "count": count}
    if qtype == "occlusion":
        # Independently sort by zIndex descending and check pairwise bounding-box intersections.
        by_z = sorted(objs, key=lambda o: o["zIndex"], reverse=True)
        candidates = []
        for i, item in enumerate(by_z):
            above = [other for other in by_z[:i] if _overlap_area(item, other) >= 400]
            below = [other for other in by_z[i + 1 :] if _overlap_area(item, other) >= 400]
            if below and not above:
                candidates.append(item)
        text = f"{candidates[0]['color']} {candidates[0]['shape'].capitalize()}" if len(candidates) == 1 else ""
        return {"answerText": text, "candidateCount": len(candidates)}
    if qtype == "relative-position":
        d = saved_spec["direction"]
        if d == "left":
            scores = [(o["x"], o) for o in objs]
        elif d == "right":
            scores = [(-o["x"], o) for o in objs]
        elif d == "top":
            scores = [(o["y"], o) for o in objs]
        else:
            scores = [(-o["y"], o) for o in objs]
        scores.sort(key=lambda pair: pair[0])
        ok = len(scores) >= 2 and abs(scores[1][0] - scores[0][0]) >= 70
        win = scores[0][1]
        return {"answerText": f"{win['color']} {win['shape'].capitalize()}" if ok else "", "marginOk": ok}
    raise ValueError(f"Unsupported scene question type: {qtype}")


def verify_scene_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    primary = _primary_scene_eval(spec)
    independent = _independent_scene_eval(spec)
    agreed = primary["answerText"] != "" and primary["answerText"] == independent["answerText"]
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "Spatial geometry engine",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent z-order & margin checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"scene-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Scene geometry verifiers disagreed.")
    return evidence


def check_scene_layout(spec: dict) -> dict:
    errors = []
    objs = spec.get("objects", [])
    if not 2 <= len(objs) <= 12:
        errors.append("Supported object count is 2–12.")
    for o in objs:
        x1, y1, x2, y2 = _bbox(o)
        if x1 < 20 or y1 < 95 or x2 > spec["width"] - 20 or y2 > spec["height"] - 55:
            errors.append("Object extends outside scene bounds.")
    if spec["questionType"] in ("counting", "relative-position"):
        for a, b in combinations(objs, 2):
            if _overlap_area(a, b) > 0:
                errors.append("Non-occlusion scene objects must not overlap.")
    if spec["questionType"] in ("occlusion", "relative-position"):
        pairs = [(o["color"], o["shape"]) for o in objs]
        if len(set(pairs)) != len(pairs):
            errors.append("Each object must have a unique (color, shape) identity.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "scene-layout-v1",
        "constraints": ["scene bounds", "explicit overlap/non-overlap rules", "unique labels or exact counts", "axis separation"],
        "objectCount": len(objs),
    }


def _draw_shape(draw: ImageDraw.ImageDraw, obj: dict, outline_override: str | None = None):
    cx, cy, half = obj["x"], obj["y"], obj["size"] / 2.0
    fill = COLORS[obj["color"]]
    outline = outline_override or INK
    shape = obj["shape"]
    if shape == "circle":
        draw.ellipse((cx - half, cy - half, cx + half, cy + half), fill=fill, outline=outline, width=3)
    elif shape == "square":
        draw.rounded_rectangle((cx - half, cy - half, cx + half, cy + half), radius=8, fill=fill, outline=outline, width=3)
    elif shape == "triangle":
        pts = [(cx, cy - half), (cx + half, cy + half * 0.85), (cx - half, cy + half * 0.85)]
        draw.polygon(pts, fill=fill, outline=outline, width=3)
    elif shape == "diamond":
        pts = [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)]
        draw.polygon(pts, fill=fill, outline=outline, width=3)


def _draw_scene_base(spec: dict):
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 18), "Controlled Object Scene", font=font(24), fill=INK)
    q_font = font(16)
    max_w = WIDTH - 60
    words = spec["question"].split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=q_font) <= max_w:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    for idx, line in enumerate(lines[:2]):
        draw.text((30, 50 + idx * 20), line, font=q_font, fill=MUTED)

    # Subtle studio grid frame
    draw.rounded_rectangle((20, 92, WIDTH - 20, HEIGHT - 48), radius=10, fill="#fcfbf8", outline="#e4e1db", width=2)
    for gx in range(80, WIDTH - 40, 80):
        draw.line((gx, 94, gx, HEIGHT - 50), fill=GRID, width=1)
    for gy in range(140, HEIGHT - 50, 80):
        draw.line((22, gy, WIDTH - 22, gy), fill=GRID, width=1)

    for obj in sorted(spec["objects"], key=lambda o: o["zIndex"]):
        _draw_shape(draw, obj)

    # Embedded color/shape key along bottom bar
    lx = 32
    ly = HEIGHT - 24
    for name, hex_color in COLORS.items():
        draw.rectangle((lx, ly - 7, lx + 14, ly + 7), fill=hex_color, outline=INK, width=1)
        draw.text((lx + 20, ly), name, font=font(14), fill=INK, anchor="lm")
        lx += 78
    return image, draw


def render_scene_question(spec: dict, path) -> None:
    clean = {
        key: spec[key]
        for key in ("family", "questionType", "width", "height", "question", "objects")
        if key in spec
    }
    image, _ = _draw_scene_base(clean)
    image.save(path, format="PNG")


def render_scene_explanation(spec: dict, evidence: dict, path) -> None:
    image, draw = _draw_scene_base(spec)
    qtype = spec["questionType"]
    obj_map = {o["id"]: o for o in spec["objects"]}

    if qtype == "counting":
        highlight_ids = evidence["primary"]["matchedIds"]
        caption = f"Answer: {evidence['primaryAnswer']} matching {spec['targetColor'].lower()} {spec['targetShape']}(s)"
    elif qtype == "occlusion":
        highlight_ids = [evidence["primary"]["topId"]]
        caption = f"Answer: {evidence['primaryAnswer']} is completely in front"
    else:
        highlight_ids = [evidence["primary"]["winnerId"]]
        caption = f"Answer: {evidence['primaryAnswer']} is farthest to the {spec['direction']}"

    for oid in highlight_ids:
        obj = obj_map[oid]
        half = obj["size"] / 2.0 + 7
        draw.ellipse(
            (obj["x"] - half, obj["y"] - half, obj["x"] + half, obj["y"] + half),
            outline=PROOF,
            width=4,
        )

    draw.text((WIDTH - 26, HEIGHT - 24), caption, font=font(16), fill=PROOF, anchor="rm")
    image.save(path, format="PNG")
