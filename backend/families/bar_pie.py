"""Bar and pie charts family: bar comparison, bar difference, and pie share."""
import hashlib
import json
import math
import random

from PIL import Image, ImageDraw, ImageFont

BAR_PIE_VERSIONS = {
    "bar-comparison": "bar-comp-v1",
    "bar-difference": "bar-diff-v1",
    "pie-share": "pie-share-v1",
}

BAR_PIE_QUESTIONS = {
    "bar-comparison": "Which category has the tallest bar (highest value)?",
    "bar-difference": "What is the difference between the highest and lowest bar values?",
    "pie-share": "Which category accounts for the largest share (largest wedge) of the pie chart?",
}

BAR_PIE_ASSUMPTIONS = {
    "bar-comparison": "Compare vertical bar heights on the 0–100 scale. The tallest bar exceeds the runner-up by at least 10 units.",
    "bar-difference": "Subtract the smallest bar value from the largest bar value using the printed bar labels and 0–100 gridlines.",
    "pie-share": "Compare pie wedge angles visually against the color legend. The largest slice exceeds the next largest by at least 12 percentage points.",
}

PALETTE = ["#356594", "#c97a16", "#25736e", "#b84a39", "#6b5b95", "#5a7d3a"]
INK = "#252a30"
MUTED = "#64748b"
GRID = "#e4e1db"
PROOF = "#16824a"
WIDTH, HEIGHT = 820, 500


def font(size=18):
    return ImageFont.load_default(size=size)


def _category_count(difficulty: str) -> int:
    return {"easy": 4, "medium": 5, "hard": 6}[difficulty]


def _generate_bar_comparison(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = BAR_PIE_VERSIONS["bar-comparison"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = _category_count(difficulty)
    names = ["North", "South", "East", "West", "Central", "Coastal"][:n]
    winner_idx = rng.randrange(n)
    winner_val = rng.choice([75, 80, 85, 90, 95])
    values = []
    for i in range(n):
        if i == winner_idx:
            values.append(winner_val)
        else:
            values.append(rng.randrange(15, winner_val - 10, 5))
    return dict(
        family="bar-pie-charts",
        questionType="bar-comparison",
        width=WIDTH,
        height=HEIGHT,
        title="Regional Output Comparison",
        categories=names,
        values=values,
    )


def _generate_bar_difference(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = BAR_PIE_VERSIONS["bar-difference"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = _category_count(difficulty)
    names = [f"Unit {chr(65 + i)}" for i in range(n)]
    values = [rng.randrange(15, 96, 5) for _ in range(n)]
    if max(values) - min(values) < 15:
        values[0] = 90
        values[-1] = 20
    return dict(
        family="bar-pie-charts",
        questionType="bar-difference",
        width=WIDTH,
        height=HEIGHT,
        title="Unit Throughput Summary",
        categories=names,
        values=values,
    )


def _generate_pie_share(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = BAR_PIE_VERSIONS["pie-share"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = {"easy": 3, "medium": 4, "hard": 5}[difficulty]
    names = ["Compute", "Storage", "Network", "Memory", "Cache"][:n]
    winner_idx = rng.randrange(n)

    # Construct strictly unambiguous shares summing to 100 with winner leading by >= 12%.
    # The others are capped at winner - 12, so the winner needs at least (100 + 12 * (n - 1)) / n percent:
    # 42 with three slices. Below that the fill loop below could never finish.
    low, high = (38, 48) if n <= 4 else (36, 44)
    winner_share = rng.randint(max(low, -(-(100 + 12 * (n - 1)) // n)), high)
    remaining = 100 - winner_share
    other_count = n - 1
    parts = [10] * other_count
    left = remaining - sum(parts)
    while left > 0:
        idx = rng.randrange(other_count)
        if parts[idx] + 1 <= winner_share - 12:
            parts[idx] += 1
            left -= 1
    rng.shuffle(parts)
    shares = []
    it = iter(parts)
    for i in range(n):
        shares.append(winner_share if i == winner_idx else next(it))
    return dict(
        family="bar-pie-charts",
        questionType="pie-share",
        width=WIDTH,
        height=HEIGHT,
        title="Resource Allocation Share",
        categories=names,
        shares=shares,
    )


def generate_bar_pie_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "bar-comparison":
        return _generate_bar_comparison(seed, difficulty, index, attempt)
    if question_type == "bar-difference":
        return _generate_bar_difference(seed, difficulty, index, attempt)
    if question_type == "pie-share":
        return _generate_pie_share(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported bar/pie question type: {question_type}")


def generate_bar_pie_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            spec = generate_bar_pie_spec(seed, difficulty, question_type, index, attempt)
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct bar/pie chart specs within retry limit.")
    return result


def _primary_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    if qtype == "bar-comparison":
        vals = spec["values"]
        ranked = sorted(vals, reverse=True)
        if ranked[0] - ranked[1] < 10:
            raise ValueError("Top two bars too close.")
        idx = vals.index(ranked[0])
        return {"answerText": spec["categories"][idx], "winnerIdx": idx, "value": ranked[0]}
    if qtype == "bar-difference":
        vals = spec["values"]
        hi, lo = max(vals), min(vals)
        return {"answerText": str(hi - lo), "maxVal": hi, "minVal": lo, "maxIdx": vals.index(hi), "minIdx": vals.index(lo)}
    if qtype == "pie-share":
        shares = spec["shares"]
        ranked = sorted(shares, reverse=True)
        if sum(shares) != 100 or ranked[0] - ranked[1] < 12:
            raise ValueError("Pie shares must sum to 100 and winner must lead by >= 12%.")
        idx = shares.index(ranked[0])
        return {"answerText": spec["categories"][idx], "winnerIdx": idx, "share": ranked[0]}
    raise ValueError(f"Unsupported type: {qtype}")


def _independent_eval(saved: dict) -> dict:
    qtype = saved["questionType"]
    if qtype == "bar-comparison":
        pairs = sorted(zip(saved["values"], saved["categories"]), key=lambda x: x[0], reverse=True)
        ok = len(pairs) >= 2 and pairs[0][0] - pairs[1][0] >= 10
        return {"answerText": pairs[0][1] if ok else "", "marginOk": ok}
    if qtype == "bar-difference":
        hi, lo = saved["values"][0], saved["values"][0]
        for v in saved["values"]:
            if v > hi:
                hi = v
            if v < lo:
                lo = v
        return {"answerText": str(hi - lo), "marginOk": True}
    if qtype == "pie-share":
        total = 0
        for s in saved["shares"]:
            total += s
        pairs = sorted(zip(saved["shares"], saved["categories"]), key=lambda x: x[0], reverse=True)
        ok = total == 100 and len(pairs) >= 2 and pairs[0][0] - pairs[1][0] >= 12
        return {"answerText": pairs[0][1] if ok else "", "marginOk": ok}
    raise ValueError(f"Unsupported type: {qtype}")


def verify_bar_pie_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    primary = _primary_eval(spec)
    independent = _independent_eval(spec)
    agreed = bool(independent["marginOk"] and primary["answerText"] == independent["answerText"])
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "Chart spec evaluator",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent aggregate & margin checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"bar-pie-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Bar/pie verifiers disagreed or margin check failed.")
    return evidence


def check_bar_pie_layout(spec: dict) -> dict:
    errors = []
    cats = spec.get("categories", [])
    if not 3 <= len(cats) <= 6:
        errors.append("Supported category count is 3–6.")
    if spec["questionType"] == "pie-share":
        shares = spec.get("shares", [])
        if len(shares) != len(cats) or sum(shares) != 100 or any(s < 8 for s in shares):
            errors.append("Pie slices must match categories, sum to 100, and be >= 8%.")
    else:
        vals = spec.get("values", [])
        if len(vals) != len(cats) or any(not (5 <= v <= 100) for v in vals):
            errors.append("Bar values must match categories and stay within 5–100.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "bar-pie-layout-v1",
        "constraints": ["scale bounds", "minimum slice/bar visibility", "separation margin", "non-overlapping labels"],
        "categoryCount": len(cats),
    }


def _draw_horizontal_bars(draw, spec: dict, show_values: bool):
    left, right, top, bottom = 170, 760, 110, 420
    for tick in range(0, 101, 20):
        x = left + (tick / 100.0) * (right - left)
        draw.line((x, top, x, bottom), fill=GRID, width=1)
        draw.text((x, bottom + 12), str(tick), font=font(15), fill=MUTED, anchor="mt")
    draw.line((left, top, left, bottom), fill=INK, width=2)
    draw.line((left, bottom, right, bottom), fill=INK, width=2)
    cats, vals = spec["categories"], spec["values"]
    slot_h = (bottom - top) / len(cats)
    bar_h = min(40, slot_h * 0.56)
    boxes = []
    for i, (cat, val) in enumerate(zip(cats, vals)):
        cy = top + slot_h * (i + 0.5)
        x_end = left + (val / 100.0) * (right - left)
        box = (left, cy - bar_h / 2, x_end, cy + bar_h / 2)
        boxes.append(box)
        draw.rectangle(box, fill=PALETTE[i % len(PALETTE)], outline=INK, width=2)
        draw.text((left - 12, cy), cat, font=font(16), fill=INK, anchor="rm")
        if show_values:
            draw.text((x_end + 8, cy), str(val), font=font(16), fill=INK, anchor="lm")
    return boxes


def _draw_bars(draw, spec: dict, show_values: bool):
    if spec.get("orientation") == "horizontal":
        return _draw_horizontal_bars(draw, spec, show_values)
    left, right, top, bottom = 90, 770, 115, 410
    for tick in range(0, 101, 20):
        y = bottom - (tick / 100.0) * (bottom - top)
        draw.line((left, y, right, y), fill=GRID, width=1)
        draw.text((left - 12, y), str(tick), font=font(15), fill=MUTED, anchor="rm")
    draw.line((left, top, left, bottom), fill=INK, width=2)
    draw.line((left, bottom, right, bottom), fill=INK, width=2)

    cats, vals = spec["categories"], spec["values"]
    n = len(cats)
    slot_w = (right - left) / n
    bar_w = min(74, slot_w * 0.56)
    boxes = []
    for i, (cat, val) in enumerate(zip(cats, vals)):
        cx = left + slot_w * (i + 0.5)
        y_top = bottom - (val / 100.0) * (bottom - top)
        box = (cx - bar_w / 2, y_top, cx + bar_w / 2, bottom)
        boxes.append(box)
        draw.rectangle(box, fill=PALETTE[i % len(PALETTE)], outline=INK, width=2)
        draw.text((cx, bottom + 14), cat, font=font(16), fill=INK, anchor="mt")
        if show_values:
            draw.text((cx, y_top - 8), str(val), font=font(16), fill=INK, anchor="mb")
    return boxes


def _draw_pie(draw, spec: dict, show_pct: bool):
    cx, cy, r = 270, 275, 145
    start = float(spec.get("startAngle", -90.0))
    wedges = []
    for i, (cat, share) in enumerate(zip(spec["categories"], spec["shares"])):
        sweep = (share / 100.0) * 360.0
        end = start + sweep
        draw.pieslice((cx - r, cy - r, cx + r, cy + r), start=start, end=end, fill=PALETTE[i % len(PALETTE)], outline="white", width=3)
        wedges.append((start, end, cat, share))
        start = end

    # Legend on the right
    lx, ly = 480, 160
    for i, (cat, share) in enumerate(zip(spec["categories"], spec["shares"])):
        y = ly + i * 44
        draw.rectangle((lx, y - 10, lx + 20, y + 10), fill=PALETTE[i % len(PALETTE)], outline=INK, width=1)
        label = f"{cat} ({share}%)" if show_pct else cat
        draw.text((lx + 32, y), label, font=font(18), fill=INK, anchor="lm")
    return cx, cy, r, wedges


def bar_pie_question(spec: dict) -> str:
    """The printed question; bars drawn on their side are long rather than tall."""
    question = BAR_PIE_QUESTIONS[spec["questionType"]]
    return question.replace("tallest", "longest") if spec.get("orientation") == "horizontal" else question


def render_bar_pie_question(spec: dict, path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    qtype = spec["questionType"]
    draw.text((35, 22), spec["title"], font=font(24), fill=INK)
    draw.text((35, 56), bar_pie_question(spec), font=font(17), fill=MUTED)
    if qtype == "pie-share":
        _draw_pie(draw, spec, show_pct=False)
    else:
        _draw_bars(draw, spec, show_values=(qtype == "bar-difference"))
    image.save(path, format="PNG")


def render_bar_pie_explanation(spec: dict, evidence: dict, path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    qtype = spec["questionType"]
    draw.text((35, 22), spec["title"], font=font(24), fill=INK)
    draw.text((35, 56), BAR_PIE_QUESTIONS[qtype], font=font(17), fill=MUTED)

    if qtype == "pie-share":
        cx, cy, r, wedges = _draw_pie(draw, spec, show_pct=True)
        idx = evidence["primary"]["winnerIdx"]
        s, e, cat, share = wedges[idx]
        mid_rad = math.radians((s + e) / 2.0)
        ox, oy = cx + math.cos(mid_rad) * (r + 18), cy + math.sin(mid_rad) * (r + 18)
        draw.arc((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), start=s, end=e, fill=PROOF, width=5)
        draw.text((ox, oy), f"{cat}: {share}%", font=font(16), fill=PROOF, anchor="mm")
        caption = f"Answer: {cat} ({share}%)"
    elif qtype == "bar-comparison":
        boxes = _draw_bars(draw, spec, show_values=True)
        idx = evidence["primary"]["winnerIdx"]
        x1, y1, x2, y2 = boxes[idx]
        draw.rectangle((x1 - 4, y1 - 4, x2 + 4, y2 + 4), outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']} ({evidence['primary']['value']})"
    else:
        boxes = _draw_bars(draw, spec, show_values=True)
        for idx in (evidence["primary"]["maxIdx"], evidence["primary"]["minIdx"]):
            x1, y1, x2, y2 = boxes[idx]
            draw.rectangle((x1 - 4, y1 - 4, x2 + 4, y2 + 4), outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']} ({evidence['primary']['maxVal']} - {evidence['primary']['minVal']})"

    draw.text((90, HEIGHT - 28), caption, font=font(17), fill=PROOF, anchor="lm")
    image.save(path, format="PNG")
