"""Financial-charts family: trend, threshold, comparison, and candlestick visual reasoning."""
import hashlib
import json
import random

from PIL import Image, ImageDraw, ImageFont

CHART_GENERATOR_VERSIONS = {
    "trend": "chart-trend-v1",
    "threshold": "chart-threshold-v1",
    "comparison": "chart-comparison-v1",
    "candlestick": "chart-candlestick-v1",
}

CHART_QUESTIONS = {
    "trend": "Did the metric finish higher or lower at the end of the period compared to the start?",
    "threshold": "How many periods closed strictly above the dashed target line?",
    "comparison": "Which series reached a higher peak value across the chart: Series Alpha or Series Beta?",
    "candlestick": "How many bullish (teal, close > open) sessions appear on the candlestick chart?",
}

CHART_ASSUMPTIONS = {
    "trend": "Read the plotted line left-to-right from the first period to the final period on the vertical 0–100 scale.",
    "threshold": "Count data markers positioned strictly above the horizontal dashed target line. All points maintain clear separation from the threshold.",
    "comparison": "Compare the maximum (peak) value reached by Series Alpha (blue) versus Series Beta (coral) across all periods.",
    "candlestick": "Each candlestick shows Open–Close as a filled body and Low–High as a vertical wick. Teal candles closed higher than they opened (bullish); coral candles closed lower (bearish).",
}

INK = "#252a30"
MUTED = "#64748b"
GRID = "#e4e1db"
ALPHA_COLOR = "#356594"
BETA_COLOR = "#b84a39"
BULL_COLOR = "#25736e"
BEAR_COLOR = "#b84a39"
TARGET_COLOR = "#8b5a2b"
PROOF = "#16824a"

WIDTH, HEIGHT = 820, 500
PLOT_LEFT, PLOT_RIGHT = 85, 775
PLOT_TOP, PLOT_BOTTOM = 115, 405


def font(size=18):
    return ImageFont.load_default(size=size)


def _period_count(difficulty: str) -> int:
    return {"easy": 6, "medium": 8, "hard": 10}[difficulty]


def _y_to_px(value: float) -> float:
    return PLOT_BOTTOM - (value / 100.0) * (PLOT_BOTTOM - PLOT_TOP)


def _generate_trend(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = CHART_GENERATOR_VERSIONS["trend"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = _period_count(difficulty)
    higher = (index + hashlib.sha256(seed.encode()).digest()[0]) % 2 == 0

    start_val = rng.randint(25, 50) if higher else rng.randint(50, 78)
    end_val = rng.randint(max(start_val + 16, 45), 92) if higher else rng.randint(12, min(start_val - 16, 55))
    values = [start_val]
    for i in range(1, n - 1):
        t = i / (n - 1)
        base = start_val + (end_val - start_val) * t
        jitter = rng.randint(-12, 12)
        values.append(int(max(8, min(94, round(base + jitter)))))
    values.append(end_val)

    labels = [f"P{i + 1}" for i in range(n)]
    return dict(
        family="financial-charts",
        questionType="trend",
        width=WIDTH,
        height=HEIGHT,
        title="Portfolio Index Trajectory",
        labels=labels,
        series=[{"name": "Portfolio Index", "values": values}],
    )


def _generate_threshold(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = CHART_GENERATOR_VERSIONS["threshold"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = _period_count(difficulty)
    threshold = rng.choice([45, 50, 55, 60])
    target_above = rng.randint(1, n - 1)
    above_flags = [True] * target_above + [False] * (n - target_above)
    rng.shuffle(above_flags)

    values = []
    for is_above in above_flags:
        if is_above:
            values.append(rng.randint(threshold + 6, 94))
        else:
            values.append(rng.randint(10, threshold - 6))

    labels = [f"W{i + 1}" for i in range(n)]
    return dict(
        family="financial-charts",
        questionType="threshold",
        width=WIDTH,
        height=HEIGHT,
        title=f"Weekly Closing Price vs {threshold} Target",
        labels=labels,
        threshold=threshold,
        series=[{"name": "Closing Value", "values": values}],
    )


def _generate_comparison(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = CHART_GENERATOR_VERSIONS["comparison"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = _period_count(difficulty)
    alpha_wins = (index + hashlib.sha256(seed.encode()).digest()[0]) % 2 == 0

    winner_peak = rng.randint(76, 94)
    loser_peak = rng.randint(48, winner_peak - 12)

    def build_series(peak: int) -> list[int]:
        vals = [rng.randint(20, max(24, peak - 14)) for _ in range(n)]
        peak_idx = rng.randrange(n)
        vals[peak_idx] = peak
        return vals

    alpha_vals = build_series(winner_peak if alpha_wins else loser_peak)
    beta_vals = build_series(loser_peak if alpha_wins else winner_peak)
    labels = [f"M{i + 1}" for i in range(n)]
    return dict(
        family="financial-charts",
        questionType="comparison",
        width=WIDTH,
        height=HEIGHT,
        title="Series Alpha vs Series Beta Performance",
        labels=labels,
        series=[
            {"name": "Series Alpha", "values": alpha_vals},
            {"name": "Series Beta", "values": beta_vals},
        ],
    )


def _generate_candlestick(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = CHART_GENERATOR_VERSIONS["candlestick"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    n = {"easy": 5, "medium": 7, "hard": 9}[difficulty]
    bull_count = rng.randint(1, n - 1)
    bull_flags = [True] * bull_count + [False] * (n - bull_count)
    rng.shuffle(bull_flags)

    candles = []
    for i, bullish in enumerate(bull_flags):
        low_body = rng.randint(20, 62)
        body_span = rng.randint(8, 22)
        high_body = low_body + body_span
        o = low_body if bullish else high_body
        c = high_body if bullish else low_body
        h = min(96, high_body + rng.randint(4, 10))
        l = max(6, low_body - rng.randint(4, 10))
        candles.append({"label": f"D{i + 1}", "open": o, "high": h, "low": l, "close": c})

    return dict(
        family="financial-charts",
        questionType="candlestick",
        width=WIDTH,
        height=HEIGHT,
        title="Daily OHLC Candlestick Sessions",
        labels=[c["label"] for c in candles],
        candles=candles,
    )


def generate_chart_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "trend":
        return _generate_trend(seed, difficulty, index, attempt)
    if question_type == "threshold":
        return _generate_threshold(seed, difficulty, index, attempt)
    if question_type == "comparison":
        return _generate_comparison(seed, difficulty, index, attempt)
    if question_type == "candlestick":
        return _generate_candlestick(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported chart question type: {question_type}")


def generate_chart_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            spec = generate_chart_spec(seed, difficulty, question_type, index, attempt)
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct chart specifications within the retry limit.")
    return result


def _primary_chart_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    if qtype == "trend":
        vals = spec["series"][0]["values"]
        delta = vals[-1] - vals[0]
        if abs(delta) < 8:
            raise ValueError("Trend difference too small for unambiguous visual inspection.")
        ans = "Higher" if delta > 0 else "Lower"
        return {"answerText": ans, "start": vals[0], "end": vals[-1], "delta": delta}
    if qtype == "threshold":
        t = spec["threshold"]
        vals = spec["series"][0]["values"]
        if any(abs(v - t) < 4 for v in vals):
            raise ValueError("Point too close to threshold line.")
        indices = [i for i, v in enumerate(vals) if v > t]
        return {"answerText": str(len(indices)), "count": len(indices), "indices": indices}
    if qtype == "comparison":
        a_vals = spec["series"][0]["values"]
        b_vals = spec["series"][1]["values"]
        a_max, b_max = max(a_vals), max(b_vals)
        if abs(a_max - b_max) < 8:
            raise ValueError("Series peaks are too close.")
        winner = "Series Alpha" if a_max > b_max else "Series Beta"
        return {"answerText": winner, "alphaPeak": a_max, "betaPeak": b_max}
    if qtype == "candlestick":
        candles = spec["candles"]
        if any(abs(c["close"] - c["open"]) < 5 for c in candles):
            raise ValueError("Candlestick body height too narrow.")
        bulls = [i for i, c in enumerate(candles) if c["close"] > c["open"]]
        return {"answerText": str(len(bulls)), "count": len(bulls), "indices": bulls}
    raise ValueError(f"Unsupported chart question type: {qtype}")


def _independent_chart_eval(saved_spec: dict) -> dict:
    """Independently parses and checks margins and reference answer without sharing helper logic."""
    qtype = saved_spec["questionType"]
    if qtype == "trend":
        pts = list(saved_spec["series"][0]["values"])
        first, last = pts[0], pts[-1]
        margin_ok = abs(last - first) >= 8
        return {
            "answerText": ("Higher" if last > first else "Lower") if margin_ok else "",
            "marginOk": margin_ok,
        }
    if qtype == "threshold":
        thresh = saved_spec["threshold"]
        pts = saved_spec["series"][0]["values"]
        above = 0
        margin_ok = True
        for val in pts:
            if abs(val - thresh) < 4:
                margin_ok = False
            if val > thresh:
                above += 1
        return {"answerText": str(above) if margin_ok else "", "count": above, "marginOk": margin_ok}
    if qtype == "comparison":
        s0, s1 = saved_spec["series"][0], saved_spec["series"][1]
        peak0 = sorted(s0["values"])[-1]
        peak1 = sorted(s1["values"])[-1]
        margin_ok = abs(peak0 - peak1) >= 8
        name = s0["name"] if peak0 > peak1 else s1["name"]
        return {"answerText": name if margin_ok else "", "marginOk": margin_ok}
    if qtype == "candlestick":
        candles = saved_spec["candles"]
        bulls = 0
        margin_ok = True
        for c in candles:
            if not (c["low"] <= min(c["open"], c["close"]) and max(c["open"], c["close"]) <= c["high"]):
                margin_ok = False
            if abs(c["close"] - c["open"]) < 5:
                margin_ok = False
            if c["close"] > c["open"]:
                bulls += 1
        return {"answerText": str(bulls) if margin_ok else "", "count": bulls, "marginOk": margin_ok}
    raise ValueError(f"Unsupported chart question type: {qtype}")


def verify_chart_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    if spec.get("source") == "User-provided data":
        from .monthly_sales import calculate, independently_check
        primary, independent = calculate(spec), independently_check(spec)
    else:
        primary = _primary_chart_eval(spec)
        independent = _independent_chart_eval(spec)
    agreed = bool(independent["marginOk"] and primary["answerText"] == independent["answerText"])
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "Chart spec evaluator",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent integer minor-unit checker" if spec.get("source") else "Independent margin & value checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"chart-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Chart verifiers disagreed or visual margin check failed.")
    return evidence


def check_chart_layout(spec: dict) -> dict:
    if spec.get("source") == "User-provided data":
        from .monthly_sales import draw_sales
        return draw_sales(spec)
    errors = []
    labels = spec.get("labels", [])
    if not 4 <= len(labels) <= 12:
        errors.append("Supported chart period count is 4–12.")
    qtype = spec["questionType"]
    if qtype == "candlestick":
        candles = spec.get("candles", [])
        if len(candles) != len(labels):
            errors.append("Candle count must match period labels.")
        for c in candles:
            if not (0 <= c["low"] <= c["high"] <= 100):
                errors.append("Candle values must stay within 0–100 axis bounds.")
            if abs(c["close"] - c["open"]) < 5:
                errors.append("Candlestick body too narrow to read clearly.")
    else:
        for s in spec.get("series", []):
            if len(s["values"]) != len(labels):
                errors.append("Series values length must match period labels.")
            if any(not (0 <= v <= 100) for v in s["values"]):
                errors.append("Series values must stay within 0–100 axis bounds.")
        if qtype == "threshold":
            t = spec.get("threshold")
            if t is None or any(abs(v - t) < 4 for v in spec["series"][0]["values"]):
                errors.append("Threshold line must have >= 4-unit separation from all points.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "chart-layout-v1",
        "constraints": ["axis bounds 0-100", "clear point/line margins", "non-overlapping x-labels", "embedded legend"],
        "periodCount": len(labels),
    }


def _draw_chart_base(spec: dict):
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    draw.text((35, 22), spec["title"], font=font(24), fill=INK)
    draw.text((35, 56), CHART_QUESTIONS[spec["questionType"]], font=font(17), fill=MUTED)

    # Horizontal gridlines and y-axis ticks (0..100 step 20)
    for tick in range(0, 101, 20):
        y = _y_to_px(tick)
        draw.line((PLOT_LEFT, y, PLOT_RIGHT, y), fill=GRID, width=1)
        draw.text((PLOT_LEFT - 12, y), str(tick), font=font(15), fill=MUTED, anchor="rm")

    draw.line((PLOT_LEFT, PLOT_TOP, PLOT_LEFT, PLOT_BOTTOM), fill=INK, width=2)
    draw.line((PLOT_LEFT, PLOT_BOTTOM, PLOT_RIGHT, PLOT_BOTTOM), fill=INK, width=2)

    labels = spec["labels"]
    n = len(labels)
    xs = [
        PLOT_LEFT + 40 + i * ((PLOT_RIGHT - PLOT_LEFT - 80) / max(1, n - 1))
        for i in range(n)
    ]
    for x, label in zip(xs, labels):
        draw.line((x, PLOT_BOTTOM, x, PLOT_BOTTOM + 6), fill=INK, width=2)
        draw.text((x, PLOT_BOTTOM + 14), label, font=font(15), fill=INK, anchor="mt")

    return image, draw, xs


def _draw_chart_data(draw, spec: dict):
    qtype = spec["questionType"]
    n = len(spec["labels"])
    xs = [
        PLOT_LEFT + 40 + i * ((PLOT_RIGHT - PLOT_LEFT - 80) / max(1, n - 1))
        for i in range(n)
    ]

    if qtype == "candlestick":
        candle_w = 24
        for x, c in zip(xs, spec["candles"]):
            bullish = c["close"] > c["open"]
            color = BULL_COLOR if bullish else BEAR_COLOR
            draw.line((x, _y_to_px(c["high"]), x, _y_to_px(c["low"])), fill=color, width=3)
            if spec.get("style") == "ohlc":
                # OHLC bar: open tick to the left, close tick to the right.
                draw.line((x - 14, _y_to_px(c["open"]), x, _y_to_px(c["open"])), fill=color, width=4)
                draw.line((x, _y_to_px(c["close"]), x + 14, _y_to_px(c["close"])), fill=color, width=4)
                continue
            y_top = _y_to_px(max(c["open"], c["close"]))
            y_bot = _y_to_px(min(c["open"], c["close"]))
            draw.rectangle((x - candle_w / 2, y_top, x + candle_w / 2, y_bot), fill=color, outline=INK, width=2)
        # Legend
        ly = HEIGHT - 52
        draw.rectangle((85, ly - 8, 103, ly + 8), fill=BULL_COLOR, outline=INK, width=1)
        draw.text((112, ly), "Bullish (close > open)", font=font(16), fill=INK, anchor="lm")
        draw.rectangle((340, ly - 8, 358, ly + 8), fill=BEAR_COLOR, outline=INK, width=1)
        draw.text((367, ly), "Bearish (close < open)", font=font(16), fill=INK, anchor="lm")
        if spec.get("style") == "ohlc":
            draw.text((600, ly), "Left tick open, right tick close", font=font(15), fill=MUTED, anchor="lm")
        return xs

    if qtype == "threshold":
        ty = _y_to_px(spec["threshold"])
        for step in range(PLOT_LEFT, PLOT_RIGHT, 18):
            draw.line((step, ty, min(step + 10, PLOT_RIGHT), ty), fill=TARGET_COLOR, width=3)
        draw.text((PLOT_RIGHT - 4, ty - 10), f"Target: {spec['threshold']}", font=font(15), fill=TARGET_COLOR, anchor="rb")

    colors = [ALPHA_COLOR, BETA_COLOR]
    if spec.get("style") == "bars":
        count = len(spec["series"])
        width = min(34, (PLOT_RIGHT - PLOT_LEFT - 80) / max(1, n - 1) * 0.7 / count)
        for idx, s in enumerate(spec["series"]):
            color = colors[idx % len(colors)]
            for x, v in zip(xs, s["values"]):
                x0 = x - width * count / 2 + idx * width
                draw.rectangle((x0, _y_to_px(v), x0 + width, PLOT_BOTTOM), fill=color, outline="white", width=1)
        ly = HEIGHT - 52
        for idx, s in enumerate(spec["series"]):
            ox = 85 + idx * 230
            draw.rectangle((ox, ly - 8, ox + 18, ly + 8), fill=colors[idx % len(colors)])
            draw.text((ox + 28, ly), s["name"], font=font(16), fill=INK, anchor="lm")
        return xs
    for idx, s in enumerate(spec["series"]):
        color = colors[idx % len(colors)]
        pts = [(x, _y_to_px(v)) for x, v in zip(xs, s["values"])]
        draw.line(pts, fill=color, width=4)
        for px, py in pts:
            if idx == 0:
                draw.ellipse((px - 6, py - 6, px + 6, py + 6), fill=color, outline="white", width=2)
            else:
                draw.rectangle((px - 5, py - 5, px + 5, py + 5), fill=color, outline="white", width=2)

    ly = HEIGHT - 52
    for idx, s in enumerate(spec["series"]):
        color = colors[idx % len(colors)]
        ox = 85 + idx * 230
        draw.line((ox, ly, ox + 28, ly), fill=color, width=4)
        draw.text((ox + 38, ly), s["name"], font=font(16), fill=INK, anchor="lm")
    return xs


def render_chart_question(spec: dict, path) -> None:
    if spec.get("source") == "User-provided data":
        from .monthly_sales import draw_sales
        draw_sales(spec, path)
        return
    clean = {
        key: spec[key]
        for key in ("family", "questionType", "width", "height", "title", "labels", "series", "threshold", "candles", "style")
        if key in spec
    }
    image, draw, _ = _draw_chart_base(clean)
    _draw_chart_data(draw, clean)
    image.save(path, format="PNG")


def render_chart_explanation(spec: dict, evidence: dict, path) -> None:
    if spec.get("source") == "User-provided data":
        from .monthly_sales import draw_sales
        draw_sales(spec, path, evidence["primary"]["index"])
        return
    image, draw, xs = _draw_chart_base(spec)
    _draw_chart_data(draw, spec)
    qtype = spec["questionType"]

    if qtype == "trend":
        vals = spec["series"][0]["values"]
        for i in (0, len(vals) - 1):
            px, py = xs[i], _y_to_px(vals[i])
            draw.ellipse((px - 12, py - 12, px + 12, py + 12), outline=PROOF, width=3)
            draw.text((px, py - 18), str(vals[i]), font=font(15), fill=PROOF, anchor="mb")
        caption = f"Answer: {evidence['primaryAnswer']} (Start {vals[0]} → End {vals[-1]})"
    elif qtype == "threshold":
        vals = spec["series"][0]["values"]
        for idx in evidence["primary"]["indices"]:
            px, py = xs[idx], _y_to_px(vals[idx])
            draw.ellipse((px - 12, py - 12, px + 12, py + 12), outline=PROOF, width=3)
        caption = f"Answer: {evidence['primaryAnswer']} period(s) strictly above {spec['threshold']}"
    elif qtype == "comparison":
        a_vals, b_vals = spec["series"][0]["values"], spec["series"][1]["values"]
        a_idx = a_vals.index(max(a_vals))
        b_idx = b_vals.index(max(b_vals))
        win_idx, win_val = (a_idx, max(a_vals)) if max(a_vals) > max(b_vals) else (b_idx, max(b_vals))
        px, py = xs[win_idx], _y_to_px(win_val)
        draw.ellipse((px - 14, py - 14, px + 14, py + 14), outline=PROOF, width=3)
        caption = f"Answer: {evidence['primaryAnswer']} (Peak {win_val} vs {min(max(a_vals), max(b_vals))})"
    else:
        for idx in evidence["primary"]["indices"]:
            c = spec["candles"][idx]
            px = xs[idx]
            y_top = _y_to_px(c["high"]) - 8
            y_bot = _y_to_px(c["low"]) + 8
            draw.rectangle((px - 18, y_top, px + 18, y_bot), outline=PROOF, width=3)
        caption = f"Answer: {evidence['primaryAnswer']} bullish session(s)"

    draw.text((85, HEIGHT - 24), caption, font=font(17), fill=PROOF, anchor="lm")
    image.save(path, format="PNG")
