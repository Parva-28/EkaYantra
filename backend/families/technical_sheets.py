"""Deterministic technical sheets with a separate reviewer overlay."""
from hashlib import sha256
from math import ceil
import random

from PIL import Image, ImageDraw, ImageFont

VERSION = "technical-sheets-v2"
CATALOG = {
    "house-blueprints": ("House blueprints", "plan-width"),
    "vehicle-blueprints": ("Vehicle blueprints", "vehicle-wheelbase"),
    "circuit-schematics": ("Circuit schematics", "circuit-trace"),
    "cad-drawings": ("Mechanical CAD drawings", "cad-hole"),
    "inventory-reports": ("Inventory reports", "inventory-shortage"),
}
SIZE = (1200, 800)
PAPER = "#fcfcf7"
INK = "#1d2933"
RULE = "#a1aeb7"
PROOF = "#197446"


def version_for(family):
    return "technical-sheets-v3" if family == "cad-drawings" else VERSION


def generate(family, seed, difficulty, question_type, count):
    version = version_for(family)
    rng = random.Random(f"{version}:{family}:{seed}:{difficulty}")
    tasks = []
    for _ in range(count):
        step = {"easy": 4, "medium": 2, "hard": 1}[difficulty]
        labels = rng.sample(list("ABC"), 3)
        dimensions = rng.sample(range(8, 16), 3)
        spec = dict(family=family, questionType=question_type, sheet=rng.randint(100, 999), version=version)
        if family == "house-blueprints":
            widths = [3000 + (size - 8) * step * 100 for size in dimensions]
            spec.update(labels=labels, widths=widths, target=labels[widths.index(max(widths))],
                        question="Which room has the greatest clear internal width? Answer A, B or C.")
        elif family == "vehicle-blueprints":
            wheelbase = rng.randrange(2460, 2970, 10)
            spec.update(labels=labels, wheelbase=wheelbase, front=rng.randrange(760, 940, 10),
                        rear=rng.randrange(640, 850, 10), target=labels[1],
                        question="Which dimension measures the wheelbase, from front axle to rear axle? Answer A, B or C.")
        elif family == "circuit-schematics":
            pin = rng.randrange(1, 4)
            refs = rng.sample(list(range(1, 7)), 3)
            spec.update(pin=pin, paths=[dict(pin=i+1, ref=f"R{ref}", ohms=220+size*step*10)
                                         for i, (ref, size) in enumerate(zip(refs, dimensions))],
                        target=f"R{refs[pin-1]}",
                        question=f"Which resistor is directly connected to pin {pin} of J1? Reply with its reference, for example R7.")
        elif family == "cad-drawings":
            diameters = [10 + (size - 8) * step for size in dimensions]
            index = rng.randrange(3)
            spec.update(labels=labels, diameters=diameters, requested=diameters[index], target=labels[index],
                        question=f"Which hole has a diameter of {diameters[index]} mm? Answer A, B or C.")
        else:
            skus = [f"WH-{number}" for number in rng.sample(range(100, 999), 5)]
            deficits = rng.sample(range(12, 18), len(skus))
            target = skus[deficits.index(max(deficits))]
            rows = []
            for sku, name, deficit in zip(skus, ("Flange nut M8", "Bearing 6203", "Cable gland M16",
                                                  "Washer M10", "Retaining ring"), deficits):
                minimum = rng.randrange(40, 145)
                gap = (deficit-10)*step if sku == target or rng.choice((True, False)) else -rng.randint(1, 16)
                rows.append(dict(sku=sku, name=name, minimum=minimum, available=minimum-gap))
            rng.shuffle(rows)
            spec.update(rows=rows, target=target,
                        question="Which SKU needs the most units to reach its minimum stock level? Reply with the SKU.")
        tasks.append(spec)
    return tasks


def verify(spec, raw):
    family = spec["family"]
    if family == "house-blueprints":
        candidates = sorted(zip(spec["widths"], spec["labels"]), reverse=True)
        answer = candidates[0][1]
        label = "Sorted internal dimensions"
        detail = f"Room {answer} has the greatest clear width at {candidates[0][0]} mm."
        if candidates[0][0] == candidates[1][0]:
            raise ValueError("There must be a unique widest room.")
    elif family == "vehicle-blueprints":
        axle_positions = {spec["front"], spec["front"] + spec["wheelbase"]}
        length = spec["front"] + spec["wheelbase"] + spec["rear"]
        endpoints = ((0, spec["front"]), tuple(sorted(axle_positions)), (0, length))
        answer, = (name for name, points in zip(spec["labels"], endpoints) if set(points) == axle_positions)
        label = "Dimension endpoints"
        detail = f"Dimension {answer} spans the two axle centers, {spec['wheelbase']} mm apart."
    elif family == "circuit-schematics":
        connection = {row["pin"]: row["ref"] for row in spec["paths"]}
        answer = connection[spec["pin"]]
        label = "Pin-to-component trace"
        detail = f"Follow the conductor from J1 pin {spec['pin']} directly to {answer}."
    elif family == "cad-drawings":
        answer, = (name for name, diameter in zip(spec["labels"], spec["diameters"])
                   if diameter == spec["requested"])
        label = "Diameter callout lookup"
        detail = f"Hole {answer} is called out as diameter {spec['requested']} mm."
    else:
        ranked = sorted((max(0, row["minimum"] - row["available"]), row["sku"]) for row in spec["rows"])
        (shortage, answer), second = ranked[-1], ranked[-2]
        if shortage <= second[0]:
            raise ValueError("There must be a unique largest shortage.")
        row = next(row for row in spec["rows"] if row["sku"] == answer)
        label = "Stock deficit calculation"
        detail = f"{answer}: {row['minimum']} minimum - {row['available']} available = {shortage} units, the largest deficit."
    if answer != spec["target"]:
        raise ValueError("Generated target disagrees with the independent sheet check.")
    return dict(primaryAnswer=spec["target"], primaryLabel="Drawing specification",
                independentAnswer=answer, independentLabel=label, agreed=True,
                explanation=detail, checkerVersion=VERSION, specSha256=sha256(raw).hexdigest())


def _font(size):
    return ImageFont.load_default(size=size)


def _text(draw, xy, content, size=23, fill=INK, anchor="lt"):
    draw.text(xy, content, fill=fill, font=_font(size), anchor=anchor)


def _line(draw, points, fill=INK, width=2):
    draw.line(points, fill=fill, width=width)


def _dim(draw, left, right, from_y, y, label, fill=INK):
    for x, slope in ((left, 1), (right, -1)):
        _line(draw, [(x, from_y), (x, y+8)], RULE)
        _line(draw, [(x+11*slope, y-5), (x, y), (x+11*slope, y+5)], fill)
    _line(draw, [(left, y), (right, y)], fill)
    mid = (left+right)//2
    width = ceil(draw.textlength(label, font=_font(21)))+14
    draw.rectangle((mid-width//2, y-28, mid+width//2, y-5), fill=PAPER)
    _text(draw, (mid, y-27), label, 21, fill, "mt")


def _house(draw, spec, selected):
    widths, x = spec["widths"], 126
    scale = 948 / (sum(widths)+400)
    top, bottom = 250, 500
    for label, width, room in zip(spec["labels"], widths, ("LIVING", "BEDROOM", "STUDY")):
        end = x+round(width*scale)
        draw.rectangle((x-5, top-6, end+5, bottom+6), outline=INK, width=6)
        door = x+30
        draw.rectangle((door, bottom, door+46, bottom+8), fill=PAPER)
        _line(draw, [(door, bottom), (door, bottom-46)])
        draw.arc((door-46, bottom-46, door+46, bottom+46), 270, 360, fill=RULE, width=2)
        window = (x+58, top-8, end-52, top+8)
        draw.rectangle(window, fill=PAPER, outline=INK, width=2)
        _line(draw, [(window[0], top), (window[2], top)], RULE)
        draw.rectangle((end-88, top+35, end-25, top+110), outline=RULE, width=2)
        _text(draw, ((x+end)//2, 366), f"{label}  /  {room}", 21, anchor="mt")
        _dim(draw, x, end, top-9, 207, f"{width}", PROOF if label == selected else INK)
        x = end+round(200*scale)
    _line(draw, [(121, 504), (121, 568), (x-round(200*scale)+5, 568), (x-round(200*scale)+5, 504)], INK, 5)
    _text(draw, (600, 535), "HALL", 18, anchor="mt")
    _text(draw, (133, 602), "Clear dimensions in millimetres   /   Single-storey plan", 22)


def _vehicle(draw, spec, selected):
    start, span = 123, 954
    facing_right = spec.get("facing") == "right"

    def m(x):
        return 2*start+span-x if facing_right else x

    def pts(points):
        return [(m(x), y) for x, y in points]
    front, length = spec["front"], spec["front"]+spec["wheelbase"]+spec["rear"]
    axle1, axle2 = start+round(span*front/length), start+round(span*(front+spec["wheelbase"])/length)
    draw.polygon(pts([(start, 427), (start+16, 370), (start+133, 348), (start+295, 262),
                      (start+510, 253), (start+672, 334), (start+910, 353), (start+954, 395),
                      (start+954, 445), (start+40, 445)]), fill="#e9eff2", outline=INK, width=4)
    draw.polygon(pts([(start+188, 344), (start+309, 280), (start+497, 273), (start+618, 340)]),
                 fill=PAPER, outline=INK, width=3)
    _line(draw, pts([(start+401, 276), (start+394, 435)]), RULE)
    _line(draw, pts([(start+625, 344), (start+632, 437)]), RULE)
    for axle in (m(axle1), m(axle2)):
        draw.ellipse((axle-59, 384, axle+59, 502), fill=PAPER, outline=INK, width=4)
        draw.ellipse((axle-34, 409, axle+34, 477), outline=RULE, width=3)
        _line(draw, [(axle-10, 443), (axle+10, 443)])
        _line(draw, [(axle, 433), (axle, 453)])
    for (left,right,y,value), label in zip(((start,axle1,548,front), (axle1,axle2,548,spec["wheelbase"]),
                                            (start,start+span,641,length)), spec["labels"]):
        left, right = sorted((m(left), m(right)))
        _dim(draw, left, right, 506, y, f"{label}  {value}", PROOF if label == selected else INK)
    _text(draw, (120, 190), "SIDE ELEVATION   /   FRONT AT " + ("RIGHT" if facing_right else "LEFT"), 21)


def _circuit(draw, spec, selected):
    draw.rectangle((132, 244, 300, 571), outline=INK, width=3)
    _text(draw, (216, 212), "J1", 25, anchor="mt")
    for row in spec["paths"]:
        y = 284+116*(row["pin"]-1)
        color = PROOF if row["ref"] == selected else INK
        _text(draw, (273,y), str(row["pin"]), 23, anchor="rm")
        _line(draw, [(300,y),(500,y)], color, 3)
        draw.rectangle((500,y-14,622,y+14), outline=color, width=3)
        _line(draw, [(622,y),(920,y)], color, 3)
        draw.ellipse((914,y-6,926,y+6), fill=PAPER, outline=color, width=2)
        _text(draw, (561,y-55), row["ref"], 23, color, "mt")
        unit = "ohm" if spec.get("version") else "Ω"
        _text(draw, (561,y+25), f"{row['ohms']} {unit}", 20, anchor="mt")
        _text(draw, (951,y), f"OUT{row['pin']}", 22, anchor="lm")
    _text(draw, (133,615), "J1   /   THREE-PIN CONNECTOR       IEC RESISTOR SYMBOLS", 19)


def _cad(draw, spec, selected):
    draw.rounded_rectangle((120,242,805,535), radius=28, outline=INK, width=4)
    draw.rectangle((899,242,997,535), outline=INK, width=4)
    _text(draw, (945,566), "End view", 20, anchor="mt")
    for x, label, diameter in zip((246, 462, 678), spec["labels"], spec["diameters"]):
        r = round(diameter*1.55)
        y = 381
        color = PROOF if label == selected else INK
        draw.ellipse((x-r,y-r,x+r,y+r), outline=color, width=4)
        _line(draw, [(x-r-12,y),(x+r+12,y)], RULE)
        _line(draw, [(x,y-r-12),(x,y+r+12)], RULE)
        modern = spec.get("version") == "technical-sheets-v3"
        elbow, end = (x+34, x+118) if modern else (x+55, x+123)
        _line(draw, [(x+r//2,y-r*3//4),(elbow,286),(end,286)], color)
        diameter_mark = "DIA " if spec.get("version") else "Ø"
        _text(draw, (elbow,258), f"{label}  {diameter_mark}{diameter}", 21, color)
    _text(draw, (120,184), "TOP VIEW   /   THROUGH-HOLES", 21)
    _text(draw, (120,603), "FLAT MOUNTING PLATE   /   ALL DIMENSIONS IN mm", 20)


def _inventory(draw, spec, selected):
    columns = (84, 259, 729, 942)
    draw.rectangle((78,208,1122,262), fill="#e7edf0")
    for x,title in zip(columns, ("SKU", "ITEM DESCRIPTION", "AVAILABLE", "MINIMUM")):
        _text(draw, (x,226), title, 21)
    for i,row in enumerate(spec["rows"]):
        y = 264 + 58*i
        if row["sku"] == selected:
            draw.rectangle((78,y,1122,y+53), fill="#e5f0e8", outline=PROOF, width=2)
        for x,value in zip(columns, (row["sku"],row["name"],row["available"],row["minimum"])):
            _text(draw, (x,y+15), str(value))
        _line(draw, [(78,y+54),(1122,y+54)], RULE)
    _text(draw, (83,590), "Unit of measure: EA   /   Available excludes reserved stock", 21)


DRAWINGS = {
    "house-blueprints": _house,
    "vehicle-blueprints": _vehicle,
    "circuit-schematics": _circuit,
    "cad-drawings": _cad,
    "inventory-reports": _inventory,
}


def _sheet(spec, selected=None, explanation=None):
    image = Image.new("RGB", SIZE, PAPER)
    draw = ImageDraw.Draw(image)
    draw.rectangle((38,35,1162,765), outline=INK, width=2)
    title = CATALOG[spec["family"]][0]
    _text(draw, (67,62), title.upper(), 32)
    _text(draw, (1134,68), f"SHEET {spec['sheet']}   /   REV A", 20, anchor="rt")
    _line(draw, [(66,110),(1135,110)])
    _line(draw, [(66,681),(1135,681)])
    DRAWINGS[spec["family"]](draw, spec, selected)
    _text(draw, (66,707), explanation or "SYNTHETIC SAMPLE   /   NOT FOR CONSTRUCTION OR PRODUCTION",
          21, PROOF if explanation else INK)
    return image


def layout(spec):
    image = _sheet(spec)
    # Check the drawing stays clear of the title block, border and footer.
    errors = []
    paper = image.getpixel((0, 0))
    for box in ((40,112,66,680), (1136,112,1160,680), (66,112,1135,148), (66,653,1135,680)):
        if image.crop(box).getextrema() != tuple((channel, channel) for channel in paper):
            errors.append("A drawing mark crossed the sheet margin.")
            break
    return dict(passed=not errors, errors=errors, checkerVersion=VERSION,
                constraints=["Clear drawing margins", "Separate title block and reviewer footer"])


def render(spec, path):
    _sheet(spec).save(path)


def proof(spec, evidence, path):
    _sheet(spec, evidence["primaryAnswer"], evidence["explanation"]).save(path)
