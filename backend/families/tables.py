"""Tables & schedules family: cell lookup, row total comparison, and open schedule slots."""
import hashlib
import json
import random

from PIL import Image, ImageDraw, ImageFont

TABLE_VERSIONS = {
    "cell-lookup": "table-lookup-v1",
    "row-aggregate": "table-sum-v1",
    "schedule-free": "table-schedule-v1",
}

TABLE_ASSUMPTIONS = {
    "cell-lookup": "Read across the requested row label and down from the requested column header to find the exact cell value.",
    "row-aggregate": "Sum all numeric columns in each row. The winning row leads the runner-up by at least 8 units.",
    "schedule-free": "A time slot is simultaneously Open only if every room column in that row displays 'Open'.",
}

INK = "#252a30"
MUTED = "#64748b"
BORDER = "#cbd5e1"
HEADER_BG = "#e8f1fa"
STRIPE_BG = "#f8f7f3"
BOOKED_BG = "#fae8e5"
BOOKED_INK = "#8b3629"
OPEN_BG = "#f0f7f4"
OPEN_INK = "#1f5f46"
PROOF = "#16824a"

WIDTH, HEIGHT = 820, 480


def font(size=18):
    return ImageFont.load_default(size=size)


def _generate_cell_lookup(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = TABLE_VERSIONS["cell-lookup"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    r_cnt, c_cnt = {"easy": (3, 3), "medium": (4, 4), "hard": (5, 4)}[difficulty]
    rows = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"][:r_cnt]
    cols = ["Q1", "Q2", "Q3", "Q4"][:c_cnt]
    grid = [[rng.randint(12, 98) for _ in cols] for _ in rows]
    tr, tc = rng.randrange(r_cnt), rng.randrange(c_cnt)
    return dict(
        family="table-grids",
        questionType="cell-lookup",
        width=WIDTH,
        height=HEIGHT,
        title="Quarterly Metric Table",
        rowHeaders=rows,
        colHeaders=cols,
        cells=grid,
        targetRow=tr,
        targetCol=tc,
        question=f"What value appears in row '{rows[tr]}' under column '{cols[tc]}'?",
    )


def _generate_row_aggregate(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = TABLE_VERSIONS["row-aggregate"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    r_cnt, c_cnt = {"easy": (3, 3), "medium": (4, 3), "hard": (5, 4)}[difficulty]
    rows = ["Team A", "Team B", "Team C", "Team D", "Team E"][:r_cnt]
    cols = ["Batch 1", "Batch 2", "Batch 3", "Batch 4"][:c_cnt]
    winner = rng.randrange(r_cnt)
    grid = []
    for r in range(r_cnt):
        if r == winner:
            grid.append([rng.randint(32, 48) for _ in cols])
        else:
            grid.append([rng.randint(10, 26) for _ in cols])
    return dict(
        family="table-grids",
        questionType="row-aggregate",
        width=WIDTH,
        height=HEIGHT,
        title="Team Output Summary Table",
        rowHeaders=rows,
        colHeaders=cols,
        cells=grid,
        question="Which row has the highest total sum across all numeric columns?",
    )


def _generate_schedule_free(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = TABLE_VERSIONS["schedule-free"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    r_cnt, c_cnt = {"easy": (4, 3), "medium": (5, 3), "hard": (6, 4)}[difficulty]
    rows = ["09:00", "10:00", "11:00", "13:00", "14:00", "15:00"][:r_cnt]
    cols = ["Room 1", "Room 2", "Room 3", "Room 4"][:c_cnt]
    open_slots = rng.randint(1, max(1, r_cnt // 2))
    flags = [True] * open_slots + [False] * (r_cnt - open_slots)
    rng.shuffle(flags)
    grid = []
    for all_open in flags:
        if all_open:
            grid.append(["Open" for _ in cols])
        else:
            row_vals = ["Open" if rng.random() < 0.45 else "Booked" for _ in cols]
            if all(v == "Open" for v in row_vals):
                row_vals[rng.randrange(c_cnt)] = "Booked"
            grid.append(row_vals)
    return dict(
        family="table-grids",
        questionType="schedule-free",
        width=WIDTH,
        height=HEIGHT,
        title="Lab Room Availability Schedule",
        rowHeaders=rows,
        colHeaders=cols,
        cells=grid,
        question="How many time slots are 'Open' in every room at the same time?",
    )


def generate_table_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "cell-lookup":
        return _generate_cell_lookup(seed, difficulty, index, attempt)
    if question_type == "row-aggregate":
        return _generate_row_aggregate(seed, difficulty, index, attempt)
    if question_type == "schedule-free":
        return _generate_schedule_free(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported table question type: {question_type}")


def generate_table_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            spec = generate_table_spec(seed, difficulty, question_type, index, attempt)
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct table specs within retry limit.")
    return result


def _primary_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    if qtype == "cell-lookup":
        r, c = spec["targetRow"], spec["targetCol"]
        return {"answerText": str(spec["cells"][r][c]), "row": r, "col": c}
    if qtype == "row-aggregate":
        totals = [sum(row) for row in spec["cells"]]
        ranked = sorted(totals, reverse=True)
        if ranked[0] - ranked[1] < 8:
            raise ValueError("Top row totals too close.")
        idx = totals.index(ranked[0])
        return {"answerText": spec["rowHeaders"][idx], "winnerRow": idx, "totals": totals}
    if qtype == "schedule-free":
        free_rows = [i for i, row in enumerate(spec["cells"]) if all(cell == "Open" for cell in row)]
        return {"answerText": str(len(free_rows)), "freeRows": free_rows}
    raise ValueError(f"Unsupported type: {qtype}")


def _independent_eval(saved: dict) -> dict:
    qtype = saved["questionType"]
    if qtype == "cell-lookup":
        target_row_name = saved["rowHeaders"][saved["targetRow"]]
        target_col_name = saved["colHeaders"][saved["targetCol"]]
        r_idx = saved["rowHeaders"].index(target_row_name)
        c_idx = saved["colHeaders"].index(target_col_name)
        return {"answerText": str(saved["cells"][r_idx][c_idx]), "ok": True}
    if qtype == "row-aggregate":
        row_sums = []
        for name, row in zip(saved["rowHeaders"], saved["cells"]):
            s = 0
            for val in row:
                s += val
            row_sums.append((s, name))
        row_sums.sort(key=lambda pair: pair[0], reverse=True)
        ok = len(row_sums) >= 2 and row_sums[0][0] - row_sums[1][0] >= 8
        return {"answerText": row_sums[0][1] if ok else "", "ok": ok}
    if qtype == "schedule-free":
        count = 0
        for row in saved["cells"]:
            if not any(cell != "Open" for cell in row):
                count += 1
        return {"answerText": str(count), "ok": True}
    raise ValueError(f"Unsupported type: {qtype}")


def verify_table_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    primary = _primary_eval(spec)
    independent = _independent_eval(spec)
    agreed = bool(independent["ok"] and primary["answerText"] == independent["answerText"])
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "Table index evaluator",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent row/cell checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"table-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Table verifiers disagreed.")
    return evidence


def check_table_layout(spec: dict) -> dict:
    errors = []
    rows, cols, cells = spec.get("rowHeaders", []), spec.get("colHeaders", []), spec.get("cells", [])
    if not (2 <= len(rows) <= 6 and 2 <= len(cols) <= 5):
        errors.append("Table dimensions outside supported 2–6 rows by 2–5 cols.")
    if len(cells) != len(rows) or any(len(r) != len(cols) for r in cells):
        errors.append("Table cell matrix dimensions mismatch headers.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "table-layout-v1",
        "constraints": ["grid dimensions", "uniform cell padding", "header alignment", "readable cell labels"],
        "rows": len(rows),
        "cols": len(cols),
    }


def _draw_table(draw, spec: dict):
    rows, cols, cells = spec["rowHeaders"], spec["colHeaders"], spec["cells"]
    left, top, right = 45, 108, WIDTH - 45
    total_cols = len(cols) + 1
    col_w = (right - left) / total_cols
    row_h = min(54, int((HEIGHT - 175) / (len(rows) + 1)))

    # Header row
    headers = ["Item" if spec["questionType"] != "schedule-free" else "Time"] + cols
    for c_idx, text in enumerate(headers):
        x1 = left + c_idx * col_w
        x2 = x1 + col_w
        draw.rectangle((x1, top, x2, top + row_h), fill=HEADER_BG, outline=BORDER, width=2)
        draw.text(((x1 + x2) / 2, top + row_h / 2), text, font=font(17), fill=INK, anchor="mm")

    cell_boxes = []
    row_boxes = []
    for r_idx, row_label in enumerate(rows):
        y1 = top + (r_idx + 1) * row_h
        y2 = y1 + row_h
        row_boxes.append((left, y1, right, y2))
        row_bg = STRIPE_BG if r_idx % 2 == 1 else "white"
        draw.rectangle((left, y1, left + col_w, y2), fill=row_bg, outline=BORDER, width=2)
        draw.text((left + col_w / 2, (y1 + y2) / 2), row_label, font=font(16), fill=INK, anchor="mm")
        row_cell_boxes = []
        for c_idx, val in enumerate(cells[r_idx]):
            x1 = left + (c_idx + 1) * col_w
            x2 = x1 + col_w
            if spec["questionType"] == "schedule-free":
                bg = OPEN_BG if val == "Open" else BOOKED_BG
                fg = OPEN_INK if val == "Open" else BOOKED_INK
            else:
                bg, fg = row_bg, INK
            draw.rectangle((x1, y1, x2, y2), fill=bg, outline=BORDER, width=2)
            draw.text(((x1 + x2) / 2, (y1 + y2) / 2), str(val), font=font(16), fill=fg, anchor="mm")
            row_cell_boxes.append((x1, y1, x2, y2))
        cell_boxes.append(row_cell_boxes)
    return row_boxes, cell_boxes


def render_table_question(spec: dict, path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    draw.text((45, 22), spec["title"], font=font(24), fill=INK)
    draw.text((45, 56), spec["question"], font=font(17), fill=MUTED)
    _draw_table(draw, spec)
    image.save(path, format="PNG")


def render_table_explanation(spec: dict, evidence: dict, path) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    draw.text((45, 22), spec["title"], font=font(24), fill=INK)
    draw.text((45, 56), spec["question"], font=font(17), fill=MUTED)
    row_boxes, cell_boxes = _draw_table(draw, spec)
    qtype = spec["questionType"]

    if qtype == "cell-lookup":
        x1, y1, x2, y2 = cell_boxes[spec["targetRow"]][spec["targetCol"]]
        draw.rectangle((x1 + 2, y1 + 2, x2 - 2, y2 - 2), outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']}"
    elif qtype == "row-aggregate":
        idx = evidence["primary"]["winnerRow"]
        x1, y1, x2, y2 = row_boxes[idx]
        draw.rectangle((x1, y1, x2, y2), outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']} (Total = {evidence['primary']['totals'][idx]})"
    else:
        for idx in evidence["primary"]["freeRows"]:
            x1, y1, x2, y2 = row_boxes[idx]
            draw.rectangle((x1, y1, x2, y2), outline=PROOF, width=4)
        caption = f"Answer: {evidence['primaryAnswer']} open slot(s) across all rooms"

    draw.text((45, HEIGHT - 28), caption, font=font(17), fill=PROOF, anchor="lm")
    image.save(path, format="PNG")
