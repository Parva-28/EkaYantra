"""Monthly observations supplied by the user. Money stays decimal until rasterization."""
from datetime import datetime
from decimal import Decimal
import re

from PIL import Image, ImageDraw

from .charts import ALPHA_COLOR, GRID, INK, MUTED, PROOF, font

VERSION = "monthly-sales-v1"
QUESTIONS = {
    "highest-sales": "Which period had the highest gross sales?",
    "lowest-sales": "Which period had the lowest gross sales?",
    "largest-increase": "Which period had the largest increase in gross sales over the preceding displayed period?",
}
AMOUNT = re.compile(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?", re.ASCII)


def build_spec(config):
    observations = {}
    for i, row in enumerate(config["rows"], 1):
        for fmt in ("%B %Y", "%b %Y", "%Y-%m"):
            try:
                period = datetime.strptime(row["period"].strip(), fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"Row {i}: enter a month and year, such as January 2026.")
        if period in observations:
            raise ValueError(f"Row {i}: duplicate period {period:%B %Y}.")
        amount = row["amount"].strip()
        if amount.startswith("₹") and config["unit"].upper() in ("INR", "₹"):
            amount = amount[1:].strip()
        if not AMOUNT.fullmatch(amount):
            raise ValueError(f"Row {i}: enter an amount with valid comma grouping and up to two decimal places.")
        value = Decimal(amount.replace(",", ""))
        if abs(value) >= 10**12:
            raise ValueError(f"Row {i}: enter an amount below one trillion in magnitude.")
        observations[period] = format(value, "f")
    rows = [{"period": p.strftime("%B %Y"), "amount": observations[p]} for p in sorted(observations)]
    return dict(family="financial-charts", questionType=config["questionType"], title=config["title"] or "Gross sales",
                unit=config["unit"], rows=rows, source="User-provided data")


def displayed(value):
    return f"{value:,.2f}".removesuffix(".00")


def calculate(spec):
    rows, kind = spec["rows"], spec["questionType"]
    values = [Decimal(row["amount"]) for row in rows]
    candidates = list(enumerate(values))
    if kind == "largest-increase":
        candidates = [(i, values[i] - values[i-1]) for i in range(1, len(values))]
    best = (min if kind == "lowest-sales" else max)(v for _, v in candidates)
    winners = [i for i, v in candidates if v == best]
    if kind == "largest-increase" and best <= 0:
        raise ValueError("No displayed period increased. Choose another question.")
    if len(winners) != 1:
        raise ValueError("These values tie. Choose another question or change the data.")
    i = winners[0]
    period, unit = rows[i]["period"], spec["unit"]
    calculation = f"{period} has the {'lowest' if kind == 'lowest-sales' else 'highest'} gross sales at {unit} {displayed(best)}."
    if kind == "largest-increase":
        calculation = (f"{rows[i-1]['period']} to {period}: {displayed(values[i])} − "
                       f"{displayed(values[i-1])} = {unit} {displayed(best)}.")
    return dict(answerText=period, index=i, calculation=calculation)


def independently_check(spec):
    # Work in integer minor units and select by sorting, independently of the Decimal extrema.
    prev = None
    ranked = []
    for row in spec["rows"]:
        whole, _, fraction = row["amount"].lstrip("+-").partition(".")
        cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
        if row["amount"].startswith("-"):
            cents = -cents
        if spec["questionType"] == "largest-increase":
            if prev is not None and cents > prev:
                ranked.append((cents - prev, row["period"]))
        else:
            ranked.append((cents, row["period"]))
        prev = cents
    ranked.sort(reverse=spec["questionType"] != "lowest-sales")
    unique = bool(ranked) and (len(ranked) == 1 or ranked[0][0] != ranked[1][0])
    return {"answerText": ranked[0][1] if unique else "", "marginOk": unique}


def draw_sales(spec, path=None, highlight=None):
    rows = spec["rows"]
    values = [Decimal(row["amount"]) for row in rows]
    labels = [displayed(v) for v in values]
    slot = max(120, max(int(font(19).getlength(label)) for label in labels) + 24)
    width, height = max(760, slot * len(rows) + 64), 470
    image = Image.new("RGB", (width, height), "#fffefb")
    draw = ImageDraw.Draw(image)
    errors, boxes = [], []

    def label(x, y, text, size, anchor):
        face = font(size)
        box = draw.textbbox((x, y), text, font=face, anchor=anchor)
        if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
            errors.append("A chart label extends outside the image. Shorten the title or unit.")
        if any(box[0] < r and box[2] > l and box[1] < b and box[3] > t for l, t, r, b in boxes):
            errors.append("Two chart labels overlap. Shorten the title or unit.")
        boxes.append(box)
        draw.text((x, y), text, font=face, anchor=anchor, fill=INK)

    label(26, 30, spec["title"], 25, "lm")
    label(26, 68, "Gross sales (" + spec["unit"] + ")", 18, "lm")
    low, high = min(values), max(values)
    columns = spec.get("style") == "bars" and low >= 0
    for y in () if columns else (130, 230, 330):
        draw.line((24, y, width-24, y), fill=GRID, width=1)
    points = []
    for i, value in enumerate(values):
        x = (i + .5) * (width - 36) / len(rows) + 18
        if columns:  # columns start at zero, so their heights compare honestly
            y = 360 - float(value / high) * 230 if high else 360
        else:
            y = 230 if high == low else 330 - float((value-low)/(high-low)) * 200
        points.append((x, y))
    if columns:
        draw.line((24, 360, width-24, 360), fill=INK, width=2)
        for x, y in points:
            draw.rectangle((x-28, y, x+28, 360), fill=ALPHA_COLOR)
    else:
        draw.line(points, fill=ALPHA_COLOR, width=4)
    for i, (x, y) in enumerate(points):
        if not columns:
            draw.ellipse((x-5,y-5,x+5,y+5), fill=ALPHA_COLOR)
        if i == highlight:
            draw.ellipse((x-11,y-11,x+11,y+11), outline=PROOF, width=3)
        label(x, y-16, labels[i], 19, "mb")
        month, year = rows[i]["period"].split()
        label(x, 382, month, 18, "mt")
        label(x, 411, year, 17, "mt")
    if path is not None:
        image.save(path, format="PNG")
    return {"passed": not errors, "errors": errors, "constraints": ["exact value at each point", "label bounds", "label separation"]}

