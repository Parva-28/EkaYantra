"""Seeded teaching images. Each case is constructed for a target and solved again from its observations."""
from decimal import Decimal
from hashlib import sha256
from itertools import groupby
from math import exp
import random

from . import field_images

from PIL import Image, ImageChops, ImageDraw, ImageFont

VERSION = "applied-visuals-v1"
# Family ID, menu label, question ID, question shown alongside the clean image.
CATALOG = {
    "earthquakes": ("Earthquake seismograms", "quake-window", "Which time window has the largest absolute ground-motion amplitude? Answer A, B or C."),
    "lab-reports": ("Laboratory reports", "lab-range", "Is the potassium result Below, Within or Above the printed inclusive interval?"),
    "ecg-strips": ("ECG rhythm strips", "ecg-count", "How many R peaks lie between the two time markers? Answer with a number."),
    "chest-phantoms": ("Chest X-ray phantoms", "phantom-region", "Which image region contains the small round bright insert? Answer A or B."),
    "cold-chain": ("Cold-chain logs", "cold-duration", "Was the temperature above 8 C for at least 30 consecutive minutes? Answer Yes or No."),
    "air-stations": ("Air-quality maps", "air-highest", "Which reporting station is in the highest category shown? Answer A, B or C."),
    "flood-maps": ("Flood extent maps", "flood-road", "Which road crosses the mapped flood area? Answer A, B or C."),
    "water-reports": ("Water-quality reports", "water-limit", "Which sample exceeds its printed limit? Answer A, B or C."),
    "inspection": ("Assembly inspection", "missing-part", "Which socket is missing its fastener compared with the reference? Answer A, B or C."),
    "electricity": ("Electricity demand", "first-overload", "At which hour does demand first exceed capacity? Answer with the hour as a number."),
    "solar-thermal": ("Solar thermal panels", "hottest-panel", "Which panel has the highest measured surface temperature? Answer A, B or C."),
    "access-plans": ("Accessible floor plans", "access-route", "Is there a step-free route from Entry to Exit with every door at least 90 cm wide? Answer Yes or No."),
}
BY_TYPE = {meta[1]: family for family, meta in CATALOG.items()}
LABELS = "ABC"


def version_for(kind):
    if kind == "hottest-panel":
        return field_images.SOLAR_VERSION
    return field_images.VERSION if kind in field_images.KINDS else VERSION


def generate(seed, difficulty, kind, count):
    rng = random.Random(f"{version_for(kind)}/{seed}/{difficulty}/{kind}")
    offset = rng.randrange(6)
    tasks = []
    for i in range(count):
        j = i + offset
        slot = j % 3
        yes = j % 2 == 0
        gap = {"easy": 12, "medium": 5, "hard": 1}[difficulty]
        spec = dict(family=BY_TYPE[kind], questionType=kind, sample=rng.randrange(10000, 99999))
        if kind in field_images.KINDS:
            spec["imageVersion"] = version_for(kind)
        if kind == "quake-window":
            spec["signal"] = field_images.quake_samples(rng, slot)
            target = LABELS[slot]
        elif kind == "lab-range":
            low, high = 350, 500
            value = [low-gap, rng.choice([low, high, 432]), high+gap][slot]
            spec.update(result=f"{value/100:.2f}", low="3.50", high="5.00", sodium=rng.randint(136,145))
            target = ["Below","Within","Above"][slot]
        elif kind == "ecg-count":
            n = 3 + j % 4
            peaks = [int(140 + (k+.5)*420/n) + rng.randint(-5,5) for k in range(n)]
            spec.update(peaks=[80,*peaks,625], window=[140,560])
            target = str(n)
        elif kind == "phantom-region":
            spec.update(cx=rng.randint(204,262) if yes else rng.randint(420,478), cy=rng.randint(174,278))
            target = "A" if yes else "B"
        elif kind == "cold-duration":
            flags = [True]*(3 if yes else 2) + [False]*3
            flags = ([False] + flags) if rng.randrange(2) else (flags + [False])
            spec["values"] = [rng.randint(9,12) if flag else rng.randint(5,8) for flag in flags]
            target = "Yes" if yes else "No"
        elif kind in ("air-highest","water-limit","hottest-panel"):
            values = [rng.randint(15,34) for _ in LABELS]
            values[slot] = rng.randint(51,70)
            spec["values"] = values
            target = LABELS[slot]
        elif kind == "flood-road":
            spec["roads"], spec["extent"] = field_images.flood_features(rng,slot)
            target = LABELS[slot]
        elif kind == "missing-part":
            spec["installed"] = [k != slot for k in range(3)]
            target = LABELS[slot]
        elif kind == "first-overload":
            limit = rng.randint(54,74)
            start = 1+j%4
            spec.update(limit=limit, values=[rng.randint(limit-15,limit) if k<start else rng.randint(limit+1,limit+12) for k in range(6)])
            target = str(8+start)
        else:
            widths = [rng.randint(90,105),rng.randint(90,105),rng.randint(90,105),rng.randint(90,105)]
            narrow = rng.randrange(2)
            widths[narrow] = 90-gap
            steps = rng.choice([2,3]) if not yes else 1-narrow
            spec.update(widths=widths, steps=steps)
            target = "Yes" if yes else "No"
        spec["constructionTarget"] = target
        tasks.append(spec)
    return tasks


def solve(s):
    kind = s["questionType"]
    if kind == "quake-window":
        signal = s["signal"]
        idx = max(range(len(signal)), key=lambda i: abs(signal[i]))
        label = LABELS[idx // 180]
        return label, f"Peak absolute amplitude {abs(signal[idx])} at {idx/18:.1f} seconds, in window {label}."
    if kind == "lab-range":
        n, lo, hi = map(Decimal,(s["result"],s["low"],s["high"]))
        answer = "Below" if n<lo else "Above" if n>hi else "Within"
        return answer, f"Potassium {n} mmol/L; inclusive interval {lo} to {hi}."
    if kind == "ecg-count":
        a,b=s["window"]
        peaks=[x for x in s["peaks"] if a<x<b]
        return str(len(peaks)), f"{len(peaks)} annotated R peaks inside the marked window."
    if kind == "phantom-region":
        answer="A" if s["cx"]<340 else "B"
        return answer, f"The inserted disk is centred at ({s['cx']}, {s['cy']}) in region {answer}."
    if kind == "cold-duration":
        longest=max((sum(1 for _ in group)*10 for above,group in groupby(s["values"],lambda v:v>8) if above),default=0)
        return "Yes" if longest>=30 else "No", f"Longest uninterrupted period above 8 C: {longest} minutes."
    if kind in ("air-highest","water-limit","hottest-panel"):
        v=s["values"]
        idx=next(i for i,n in enumerate(v) if n>50) if kind=="water-limit" else v.index(max(v))
        return LABELS[idx], f"Readings A / B / C: {v[0]} / {v[1]} / {v[2]}. Selected {LABELS[idx]}."
    if kind=="flood-road":
        if "roads" in s:
            label = field_images.flooded_road(s)
            return label, f"Road {label} intersects the simulated flood polygon."
        road=next(k for k in range(3) if s["top"] <= 155+75*k <= s["bottom"])
        return LABELS[road], f"Only road {LABELS[road]} overlaps the blue flood polygon."
    if kind=="missing-part":
        label=LABELS[s["installed"].index(False)]
        return label, f"Socket {label} is occupied in the reference and empty in the inspected assembly."
    if kind=="first-overload":
        hour=next(8+i for i,n in enumerate(s["values"]) if n>s["limit"])
        return str(hour), f"At {hour}:00 demand is {s['values'][hour-8]} MW, above {s['limit']} MW."
    open_doors=[w>=90 and i!=s["steps"] for i,w in enumerate(s["widths"])]
    upper,lower=all(open_doors[:2]),all(open_doors[2:])
    return "Yes" if upper or lower else "No", f"Upper route passable: {upper}. Lower route passable: {lower}."


def verify(s, raw):
    answer, explanation=solve(s)
    if answer!=s["constructionTarget"]:
        raise ValueError("Observation solver disagrees with the constructed case")
    return dict(agreed=True,primaryAnswer=s["constructionTarget"],independentAnswer=answer,
                primaryLabel="Seeded case target",independentLabel="Observation solver",
                explanation=explanation,specSha256=sha256(raw).hexdigest(),checkerVersion=s.get("imageVersion", VERSION))


def layout(s):
    errors = []
    for label, evidence in (("input", None), ("proof", {"explanation": solve(s)[1]})):
        image = draw_image(s, evidence)
        marks = ImageChops.difference(image, Image.new("RGB", image.size, "#fffefa"))
        bounds = marks.getbbox()
        if not bounds or min(bounds[:2]) < 4 or bounds[2] > 676 or bounds[3] > 456:
            errors.append(f"{label} content touches the canvas edge or is empty")
        if not marks.crop((0, 100, 680, 390)).getbbox():
            errors.append(f"{label} has no visible observation")
    return dict(passed=not errors, errors=errors,
                constraints=["Visible observation area", "Clean and proof canvas margins"], checkerVersion=VERSION)


def draw_image(s, evidence=None):
    im=Image.new("RGB",(680,460),"#fffefa")
    d=ImageDraw.Draw(im)
    ink="#203446"
    blue="#286999"
    def text(x,y,value,size=19,color=ink):
        d.text((x,y),str(value),font=ImageFont.load_default(size=size),fill=color)
    kind=s["questionType"]
    text(26,18,CATALOG[s["family"]][0],29)
    subtitle = f"Synthetic teaching image   /   Sample {s['sample']}"
    if s.get("imageVersion"):
        subtitle = {"phantom-region":"PA chest radiograph  /  simulated bright insert",
                    "air-highest":"Ganges delta  /  simulated station readings",
                    "flood-road":"Ganges delta  /  simulated flood extent and roads",
                    "hottest-panel":"Simulated infrared inspection  /  calibrated peak readings",
                    "quake-window":"Simulated seismic station  /  vertical ground motion"}[kind]
    text(26,63,subtitle,16)
    if s.get("imageVersion") and kind in ("air-highest","flood-road"):
        field_images.draw_map(im,s,evidence)
        legend = "Station index   Low 0-24   /   Medium 25-49   /   High 50+" if kind=="air-highest" else "Blue area: flood extent     Pale lines: scenario roads A, B and C"
        text(26,367,legend,16)
    elif s.get("imageVersion") and kind=="phantom-region":
        field_images.draw_chest(im,s,evidence)
    elif kind=="quake-window":
        field_images.draw_quake(im,s,evidence)
        text(68,364,"Elapsed time (seconds)    /    amplitude in relative units",16)
    elif kind in ("lab-range","water-limit"):
        if kind=="lab-range":
            analytes=[["Sodium",s["sodium"],"mmol/L","135 - 145"],["Potassium",s["result"],"mmol/L",s["low"]+" - "+s["high"]]]
            if s.get("potassiumFirst"): analytes.reverse()
            rows=[["Analyte","Result","Units","Reference interval"],*analytes]
        else:
            rows=[["Sample","Nitrate","Unit","Scenario limit"]]+[[c,n,"mg/L","50"] for c,n in zip(LABELS,s["values"])]
        for i,row in enumerate(rows):
            y=120+52*i
            d.rectangle((25,y,654,y+47),fill="#e4eff6" if i==0 else "#f1f4f1")
            for x,v in zip([40,210,340,455],row): text(x,y+12,v)
    elif kind=="ecg-count":
        for x in range(30,651,10): d.line((x,136,x,340),fill="#f3dbdf")
        for y in range(140,341,10): d.line((30,y,650,y),fill="#f3dbdf")
        for x in s["window"]: d.line((x,124,x,350),fill=blue,width=3)
        wave=[]
        for x in range(32,650):
            v=sum(82*exp(-((x-p)/2.3)**2)-18*exp(-((x-p-5)/2.7)**2)+13*exp(-((x-p-19)/6)**2) for p in s["peaks"])
            wave.append((x,round(260-v)))
        d.line(wave,fill=ink,width=2)
        if evidence:
            for p in s["peaks"]:
                if s["window"][0]<p<s["window"][1]: d.ellipse((p-5,172,p+5,182),outline=blue,width=3)
    elif kind=="phantom-region":
        d.rectangle((100,103,580,377),fill="#21242a")
        for x,label in [(155,"A"),(365,"B")]:
            d.ellipse((x,118,x+160,355),fill="#50565b")
            for y in range(138,302,24): d.arc((x-6,y,x+163,y+56),5,168,fill="#85898e",width=3)
            text(x+10,109,label,23,"white")
        d.line((340,116,340,350),fill="#bbbfc3",width=5)
        x,y=s["cx"],s["cy"]
        d.ellipse((x-9,y-9,x+9,y+9),fill="#ededed")
        if evidence: d.ellipse((x-18,y-18,x+18,y+18),outline="#ffc44d",width=3)
    elif kind=="cold-duration":
        text(30,110,"Each bar represents one full 10-minute interval (degrees C).")
        for i,v in enumerate(s["values"]):
            x=46+i*82
            d.rectangle((x,330-13*v,x+45,330),fill=blue)
            text(x,300-13*v,v)
            text(x,340,str(i*10)+"m",15)
        d.line((35,226,640,226),fill="#b25422",width=2)
    elif kind in ("air-highest","flood-road"):
        d.rectangle((40,115,640,338),fill="#ecf1e6")
        if kind=="flood-road":
            x=s["left"]
            d.polygon([(x,s["top"]),(x+148,s["top"]+5),(x+120,s["bottom"]),(x-22,s["bottom"]-4)],fill="#82bce0")
            for i,c in enumerate(LABELS):
                y=155+i*75
                d.line((100,y,605,y),fill=ink,width=4)
                text(63,y-11,c)
            text(42,350,"Blue area: mapped flood extent")
        else:
            text(42,349,"Index bands: Low 0-24   |   Medium 25-49   |   High 50+")
            for c,n,(x,y) in zip("ABCD",[*s["values"],None],[(140,170),(334,240),(465,145),(510,276)]):
                d.ellipse((x-8,y-8,x+8,y+8),fill=blue)
                text(x+14,y-12,f"{c}: {n if n is not None else 'No data'}")
    elif kind=="missing-part":
        for y,title,occupied in [(165,"Reference",[True]*3),(280,"Inspection",s["installed"])]:
            text(30,y,title)
            for i,filled in enumerate(occupied):
                x=220+130*i
                d.ellipse((x-26,y-22,x+26,y+30),fill="#c8cdd0",outline=ink,width=2)
                d.ellipse((x-12,y-8,x+12,y+16),fill="#647886" if filled else "#202529")
                if filled: d.line((x-8,y+4,x+8,y+4),fill="white",width=2)
                text(x-6,y+36,LABELS[i])
    elif kind=="first-overload":
        limit=s["limit"]
        columns=s.get("style")=="bars"
        text(30,105,f"Capacity {limit} MW   |   Blue {'columns' if columns else 'line'}: demand (MW)")
        points=[(82+i*100,330-(n-35)*3) for i,n in enumerate(s["values"])]
        if columns:
            for x,y in points: d.rectangle((x-24,y,x+24,338),fill="#8fb8d6",outline=blue,width=2)
        d.line((55,330-(limit-35)*3,615,330-(limit-35)*3),fill="#b25422",width=3)
        if not columns: d.line(points,fill=blue,width=3)
        for i,(x,y) in enumerate(points):
            if not columns: d.ellipse((x-4,y-4,x+4,y+4),fill=blue)
            text(x-10,y-28,s["values"][i]);text(x-18,345,f"{8+i}:00")
    elif kind=="hottest-panel" and s.get("imageVersion"):
        field_images.draw_solar(im,s,evidence)
    elif kind=="hottest-panel":
        for i,v in enumerate(s["values"]):
            x=55+205*i
            d.rectangle((x,145,x+150,298),fill="#46386c")
            for k,col in enumerate(["#71406e","#b95656","#e08d51" if v<50 else "#fff19b"]):
                margin=16+13*k
                d.ellipse((x+margin,145+margin,x+150-margin,298-margin),fill=col)
            text(x,311,f"{LABELS[i]}    {v} C")
        text(52,352,"Labels show each panel's peak surface temperature.")
    else:
        for y in (165,290):
            d.line((95,225,95,y,580,y,580,225),fill=blue,width=5)
        text(28,211,"Entry");text(590,211,"Exit")
        for i,w in enumerate(s["widths"]):
            x=180+(i%2)*215;y=165+(i//2)*125
            d.rectangle((x,y-23,x+128,y+24),fill="#e4eff6",outline=ink)
            text(x+6,y-10,f"{w} cm"+(" / steps" if i==s["steps"] else ""),16)
        text(48,345,"Unmarked doors are step-free. Lines are corridors.")
    if evidence: text(22,407,evidence["explanation"],16,"#18573f")
    return im


def render(s,path):
    draw_image(s).save(path)


def proof(s,evidence,path):
    draw_image(s,evidence).save(path)
