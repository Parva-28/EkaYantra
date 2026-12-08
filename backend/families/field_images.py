"""Offline source imagery and synthetic overlays for the field-image benchmarks."""
from functools import lru_cache
import json
from math import cos, exp, sin
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

ASSETS = Path(__file__).with_name("assets")
VERSION = "field-images-v2"
SOLAR_VERSION = "solar-camera-v2"
KINDS = {"air-highest", "flood-road", "phantom-region", "quake-window", "hottest-panel"}
MAP_BOX = (26, 116, 654, 360)
BOUNDS = (87.7, 21.4, 90.5, 22.8)
STATIONS = [(88.36, 22.57), (88.16, 22.03), (89.12, 22.66)]
BANDS = "ABC"


def quake_samples(rng, slot):
    peak = rng.randint(50, 135) + slot * 180
    signal = []
    for t in range(540):
        dt = t - peak
        envelope = exp(-abs(dt) / (12 if dt < 0 else 24))
        motion = 48 * envelope * (cos(dt * 1.7) + .22 * sin(dt * .7))
        signal.append(round(motion + rng.uniform(-2, 2)))
    return signal


def flood_features(rng, slot):
    roads = []
    for i in range(3):
        y = 36 + i * 80
        roads.append([(x, y + rng.randint(-13, 13)) for x in (36, 108, 200, 295, 375, 490, 588)])
    cx, cy = roads[slot][rng.choice((2, 3, 4))]
    offsets = [(-72,-10),(-47,-20),(-23,-17),(4,-29),(34,-18),(57,-20),
               (73,-4),(49,11),(32,9),(9,27),(-13,19),(-41,22),(-57,9)]
    return roads, [(cx + dx, cy + dy) for dx, dy in offsets]


def flooded_road(s):
    extent = Image.new("1", (628, 244))
    ImageDraw.Draw(extent).polygon([tuple(p) for p in s["extent"]], fill=1)
    hits = []
    for label, path in zip(BANDS, s["roads"]):
        line = Image.new("1", extent.size)
        ImageDraw.Draw(line).line([tuple(p) for p in path], fill=1)
        if ImageChops.logical_and(line, extent).getbbox():
            hits.append(label)
    if len(hits) != 1:
        raise ValueError("Flood extent must intersect exactly one road")
    return hits[0]


def project(lon, lat):
    west, south, east, north = BOUNDS
    return (round((lon-west)/(east-west)*628), round((north-lat)/(north-south)*244))


@lru_cache(maxsize=1)
def map_base():
    with Image.open(ASSETS/"delta-satellite.jpg") as source:
        base = ImageEnhance.Contrast(source.resize((628,244), Image.Resampling.LANCZOS)).enhance(1.24)
    draw = ImageDraw.Draw(base)
    rivers = json.loads((ASSETS/"delta-rivers.json").read_text())
    for line in rivers:
        draw.line([project(*p) for p in line], fill="#8cbac4", width=1)
    return base


def tag(draw, x, y, label, fill="#1e3746"):
    font = ImageFont.load_default(size=15)
    width = round(draw.textlength(label, font=font))
    draw.rounded_rectangle((x,y,x+width+12,y+22),radius=4,fill=fill)
    draw.text((x+6,y+2),label,font=font,fill="white")


def draw_map(im, s, proof):
    base = map_base().copy()
    draw = ImageDraw.Draw(base)
    if s["questionType"] == "air-highest":
        for label, point, value in zip(BANDS, STATIONS, s["values"]):
            x,y = project(*point)
            draw.ellipse((x-7,y-7,x+7,y+7),fill="#ecab54" if value>=50 else "#92d4bf",outline="#102a35",width=2)
            tag(draw,x+9,y-12,f"{label}   {value}")
            if proof and value == max(s["values"]):
                draw.ellipse((x-12,y-12,x+12,y+12),outline="#ffe58b",width=3)
        tag(draw,350,173,"Sundarbans")
    else:
        poly = [tuple(p) for p in s["extent"]]
        ImageDraw.Draw(base,"RGBA").polygon(poly,fill=(3,137,220,185),outline=(170,234,255,255),width=2)
        answer = flooded_road(s) if proof else None
        for label, road in zip(BANDS,s["roads"]):
            points = [tuple(p) for p in road]
            draw.line(points,fill="#353730",width=5)
            draw.line(points,fill="#ffdb76" if label==answer else "#fff0ba",width=3 if label==answer else 2)
            tag(draw,6,points[0][1]-10,label)
    im.paste(base,MAP_BOX[:2])


def draw_chest(im,s,proof):
    with Image.open(ASSETS/"chest-pa.jpg") as source:
        film = source.resize((350,284),Image.Resampling.LANCZOS)
    im.paste(film,(165,103))
    draw = ImageDraw.Draw(im)
    tag(draw,171,108,"A")
    tag(draw,482,108,"B")
    x,y=s["cx"],s["cy"]
    draw.ellipse((x-7,y-7,x+7,y+7),fill="#f5f5f5")
    if proof:
        draw.ellipse((x-15,y-15,x+15,y+15),outline="#fbd76e",width=3)


def draw_quake(im,s,proof):
    draw = ImageDraw.Draw(im)
    x0,y0 = 69,237
    for x in range(x0,x0+541,30):
        draw.line((x,140,x,331),fill="#d7e1df")
    for y in range(y0-80,y0+81,20):
        draw.line((x0,y,x0+540,y),fill="#d7e1df")
    for i,label in enumerate(BANDS):
        tag(draw,x0+i*180+4,115,label)
        draw.line((x0+i*180,140,x0+i*180,331),fill="#778b8b")
    points=[(x0+i,y0-round(v*1.45)) for i,v in enumerate(s["signal"])]
    draw.line(points,fill="#194c56",width=2)
    for seconds in (0,10,20,30):
        draw.text((x0+seconds*18-5,334),str(seconds),font=ImageFont.load_default(size=15),fill="#233e48")
    if proof:
        idx=max(range(len(points)),key=lambda i:abs(s["signal"][i]))
        x,y=points[idx]
        draw.ellipse((x-8,y-8,x+8,y+8),outline="#b34316",width=3)

_SOLAR_PALETTE = [(12,12,36),(35,22,78),(92,28,107),(162,45,88),
                  (220,78,49),(249,141,42),(253,209,83),(255,248,195)]
_SOLAR_BANDS = list(zip(_SOLAR_PALETTE, _SOLAR_PALETTE[1:]))


def _thermal(value):
    """Palette colour for a temperature. Same arithmetic as before, written out so ~750k calls per image stay cheap."""
    scaled = (value-10)/70*7
    if scaled > 6.999:
        scaled = 6.999
    if scaled < 0:
        scaled = 0
    band = int(scaled)
    frac = scaled-band
    (a0, a1, a2), (b0, b1, b2) = _SOLAR_BANDS[band]
    return (round(a0*(1-frac)+b0*frac), round(a1*(1-frac)+b1*frac), round(a2*(1-frac)+b2*frac))


def draw_solar(im, s, proof):
    """A calibrated thermal-camera view of a three-panel array."""
    im.paste(_solar_camera(s["sample"], tuple(s["values"]), bool(proof)), (26,106))
    draw = ImageDraw.Draw(im)
    draw.text((28,373),"10 C                 THERMAL SCALE                       80 C",font=ImageFont.load_default(size=16),fill="#203446")


@lru_cache(maxsize=1)
def _solar_hotspot():
    """12 x the hotspot glow at each cell of a panel; the same for every panel and every task."""
    return [[12*exp(-((k/172-.58)**2+((y-45)/166-.38)**2)/.018) for k in range(172)] for y in range(45,211)]


@lru_cache(maxsize=32)
def _solar_camera(sample, values, proof):
    """The camera picture is fully determined by its seed, panel values and proof flag, so it is drawn once and reused."""
    import random
    uniform = random.Random(sample).uniform
    thermal = _thermal
    width, height = 628, 264

    # Same random draws in the same order as the original pixel-by-pixel loops; pixels are written in one batch.
    canvas = [thermal(14 + y/90 + uniform(-1.5,1.5)) for y in range(height) for x in range(width)]
    hot = _solar_hotspot()
    for i, value in enumerate(values):
        left = 28+i*201
        for y in range(45,211):
            row = hot[y-45]
            start = y*width + left + round((211-y)*.12)
            for k in range(172):
                # Textured cell surfaces, a local hotspot, and cooler metal frames.
                temp = value-12+row[k]+uniform(-1.2,1.2)
                canvas[start+k] = thermal(temp if temp < value else value)
    camera = Image.new("RGB", (width, height))
    camera.putdata(canvas)
    # Panel outlines sit at least 7 px clear of the next panel, so drawing them after all the pixels changes nothing.
    draw = ImageDraw.Draw(camera)
    for i, value in enumerate(values):
        left = 28+i*201
        corners=[(left+20,45),(left+192,45),(left+172,211),(left,211),(left+20,45)]
        draw.line(corners,fill="#d2b7ad",width=3)
        for cell in range(1,6):
            x=left+round(cell*172/6)
            draw.line((x+20,47,x,209),fill="#6b5380",width=1)
        for cell in range(1,9):
            y=45+round(cell*166/9);shift=round((211-y)*.12)
            draw.line((left+shift,y,left+172+shift,y),fill="#6b5380",width=1)
        label="ABC"[i]
        tag(draw,left+22,14,f"{label}   max {value} C")
        if proof and value==max(values):
            draw.line(corners,fill="#d8ffb5",width=4)
    for x in range(25,603):
        draw.line((x,238,x,249),fill=thermal(10+(x-25)/578*70))
    return camera
