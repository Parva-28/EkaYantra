"""Synthetic river gauges with an inclusive, station-specific threshold."""
import hashlib
import random

from PIL import Image, ImageDraw, ImageFont

QUESTION = "Does the water level reach or exceed the marked threshold? Answer Yes or No."
VERSION = "river-gauge-v1"
WATER = (48, 129, 174)
MARK = (163, 70, 27)


def generate(seed, difficulty, question_type, count):
    rng = random.Random(f"{VERSION}:{seed}:{difficulty}")
    tasks = []
    first_above = rng.randrange(2)
    for index in range(count):
        threshold = rng.randint(16, 34)
        gap = rng.choice({"easy": [6, 7, 8], "medium": [2, 3, 4], "hard": [1]}[difficulty])
        above = (index + first_above) % 2 == 0
        level = threshold + gap if above else threshold - gap
        if above and index % 4 in (0, 1):
            level = threshold
        tasks.append(dict(family="river-gauges", questionType=question_type, level=level,
                          threshold=threshold, station=rng.randint(100, 999)))
    return tasks


def verify(spec, raw):
    level, limit = spec["level"], spec["threshold"]
    answer = "Yes" if level >= limit else "No"
    return dict(primaryAnswer=answer, primaryLabel="Reading in decimetres", specSha256=hashlib.sha256(raw).hexdigest(),
                checkerVersion=VERSION, explanation=f"Water level {level/10:.1f} m; marked threshold {limit/10:.1f} m. Answer: {answer}.")


def layout(spec):
    valid = all(0 < spec[k] < 50 for k in ("level", "threshold"))
    return dict(passed=valid, errors=[] if valid else ["Gauge reading outside scale"],
                checkerVersion=VERSION, constraints=["Both marks within the 0 to 5 metre scale"])


def render(spec, path):
    image = Image.new("RGB", (640, 540), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=20)
    draw.text((32, 18), f"River gauge  /  Station {spec['station']}", fill="#182330", font=ImageFont.load_default(size=28))
    feet = spec.get("units") == "ft"
    draw.text((32, 60), f"Synthetic observation   |   Scale in {'feet' if feet else 'metres'}", fill="#455970", font=font)
    draw.rectangle((170, 105, 310, 455), fill="#eff4f6", outline="#445566")
    water_y = 455 - 7 * spec["level"]
    draw.rectangle((172, water_y, 308, 454), fill=WATER)
    if feet:  # one foot is 0.3048 m, and one decimetre is 7 px on this gauge
        for tick in range(0, 17):
            y = round(455 - 7 * tick * 3.048)
            draw.line((157, y, 170, y), fill="#344955", width=2)
            if tick % 2 == 0:
                draw.text((148, y), str(tick), fill="#182330", font=font, anchor="rm")
    else:
        for tick in range(0, 51, 5):
            y = 455 - 7 * tick
            draw.line((157, y, 170, y), fill="#344955", width=2)
            draw.text((148, y), f"{tick/10:.1f}", fill="#182330", font=font, anchor="rm")
    y = 455 - 7 * spec["threshold"]
    draw.line((311, y, 365, y), fill=MARK, width=3)
    mark = f"{spec['threshold'] / 3.048:.1f} ft" if feet else f"{spec['threshold']/10:.1f} m"
    draw.text((374, y), f"Threshold {mark}", fill=MARK, font=font, anchor="lm")
    image.save(path)


def verify_png(path, evidence, spec):
    with Image.open(path) as img:
        water_y = next(y for y in range(img.height) if img.getpixel((240, y)) == WATER)
        marker = [y for y in range(img.height) if img.getpixel((335, y)) == MARK]
    marker_y = marker[len(marker)//2]
    answer = "Yes" if water_y <= marker_y else "No"
    if (answer != evidence["primaryAnswer"] or 455-water_y != 7*spec["level"]
            or 455-marker_y != 7*spec["threshold"]):
        raise ValueError("PNG waterline or threshold disagrees with station data")
    evidence.update(independentLabel="Waterline and threshold in saved PNG", independentAnswer=answer,
                    agreed=True, waterlinePixelY=water_y, thresholdPixelY=marker_y)


def proof(spec, evidence, path):
    render(spec, path)
    with Image.open(path) as source:
        image = source.copy()
    draw = ImageDraw.Draw(image)
    draw.text((24, 493), evidence["explanation"], fill="#205943", font=ImageFont.load_default(size=20))
    image.save(path)
