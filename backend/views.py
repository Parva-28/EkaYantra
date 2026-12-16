"""Family-aware display views: the same task data redrawn another way, then verified again.

Each view changes how a saved task is drawn (horizontal bars, a transposed table, a car
facing the other way) or reorders what the image shows. The view's answer key is derived
from the change itself, never from the solver, so the family's two verifiers still check
it independently. A view that fails the layout check or verification is not offered.
The workspace shows them for display. The Understanding study (backend/understanding.py)
saves the same redraws as tasks and scores models on them.
"""
from __future__ import annotations

import base64
import io
import json
import random
from collections import OrderedDict
from copy import deepcopy
from decimal import Decimal
from typing import Callable, Optional, Tuple

from .comparison import _rearrange
from .families import river_gauges
from .families.bar_pie import bar_pie_question
from .families.networks import independent_bfs
from .rendering import check_layout, render_question
from .verification import VerificationError, verify_saved_graph

LABELS = "ABC"
_CACHE: "OrderedDict[str, list[dict]]" = OrderedDict()
_CACHE_SIZE = 64

Transform = Callable[[dict, random.Random], Optional[Tuple[dict, str]]]


def _permutation(rng: random.Random, n: int) -> list[int]:
    order = list(range(n))
    for _ in range(20):
        rng.shuffle(order)
        if order != list(range(n)):
            return order
    return order[1:] + order[:1]


def _relabel(spec, rng):
    """Give the same marks different letters; the answer letter follows its mark."""
    letters = sorted(spec["labels"])
    for _ in range(20):
        order = _permutation(rng, len(letters))
        mapping = {old: letters[order[i]] for i, old in enumerate(letters)}
        if mapping[spec["target"]] != spec["target"]:
            break
    out = dict(spec, labels=[mapping[label] for label in spec["labels"]], target=mapping[spec["target"]])
    return out, f"Letters reassigned, so the answer moves from {spec['target']} to {out['target']}."


def _reorder_with_labels(fields):
    def apply(spec, rng):
        order = _permutation(rng, len(spec[fields[0]]))
        out = dict(spec, **{field: [spec[field][i] for i in order] for field in fields})
        return out, "Same labelled items in a different order. The answer stays the same."
    return apply


def _bar_horizontal(spec, rng):
    if spec["questionType"] == "pie-share":
        return None
    return dict(spec, orientation="horizontal"), \
        "Same values with the axes swapped: categories down the side, values along the bottom."


def _bar_reorder(spec, rng):
    key = "shares" if spec["questionType"] == "pie-share" else "values"
    order = _permutation(rng, len(spec["categories"]))
    out = dict(spec, categories=[spec["categories"][i] for i in order], **{key: [spec[key][i] for i in order]})
    what = "slices" if key == "shares" else "bars"
    return out, f"Same {what} in a different order. The answer stays the same."


def _pie_rotate(spec, rng):
    if spec["questionType"] != "pie-share":
        return None
    return dict(spec, startAngle=0), "Same shares, with the first slice starting at 3 o'clock instead of 12."


def _chart_bars(spec, rng):
    if spec["questionType"] == "candlestick":
        return None
    if spec.get("source"):  # monthly sales supplied by the user
        if any(Decimal(row["amount"]) < 0 for row in spec["rows"]):
            return None
        return dict(spec, style="bars"), "Same monthly amounts drawn as columns from zero instead of a line."
    return dict(spec, style="bars"), "Same values drawn as columns instead of a line."


def _candle_ohlc(spec, rng):
    if spec["questionType"] != "candlestick":
        return None
    return dict(spec, style="ohlc"), ("Same sessions drawn as OHLC bars: the wick is the range, the left tick "
                                      "the open and the right tick the close. The count is unchanged.")


def _candle_reorder(spec, rng):
    if spec["questionType"] != "candlestick":
        return None
    order = _permutation(rng, len(spec["candles"]))
    candles = [dict(spec["candles"][i], label=spec["labels"][k]) for k, i in enumerate(order)]
    return dict(spec, candles=candles), "Same sessions in a different order. The number of bullish sessions is unchanged."


def _power_columns(spec, rng):
    return dict(spec, style="bars"), "Same hourly demand drawn as columns against the capacity line."


def _lab_rows(spec, rng):
    return dict(spec, potassiumFirst=True), "The potassium row is printed first. The answer stays the same."


LAB_RESULTS = {"Below": ("Within", "4.32"), "Within": ("Above", "5.10"), "Above": ("Below", "3.40")}


def _lab_result(spec, rng):
    old = spec["constructionTarget"]
    new, value = LAB_RESULTS[old]
    return dict(spec, result=value, constructionTarget=new), \
        f"A different potassium result ({value} mmol/L) is printed, so the answer moves from {old} to {new}."


SAMPLES_PER_WINDOW = 180  # 10 seconds at 18 samples a second


def _quake_gain(spec, rng):
    return dict(spec, signal=[round(v / 2) for v in spec["signal"]]), \
        "Station gain halved: every swing is drawn half as tall. The loudest window is the same."


def _quake_shift(spec, rng):
    old = LABELS.index(spec["constructionTarget"])
    step = -SAMPLES_PER_WINDOW if old == len(LABELS) - 1 else SAMPLES_PER_WINDOW
    signal = spec["signal"][-step:] + spec["signal"][:-step]
    new = LABELS[old + (1 if step > 0 else -1)]
    when = "later" if step > 0 else "earlier"
    return dict(spec, signal=signal, constructionTarget=new), \
        f"The same recording is redrawn 10 seconds {when}, so the largest motion moves from {LABELS[old]} to {new}."


def _flood_relabel(spec, rng):
    order = _permutation(rng, len(spec["roads"]))
    old = LABELS.index(spec["constructionTarget"])
    new = LABELS[order.index(old)]
    note = (f"Road letters reassigned, so the answer moves from {LABELS[old]} to {new}." if new != LABELS[old]
            else "Road letters reassigned. The flooded road keeps its letter.")
    return dict(spec, roads=[spec["roads"][i] for i in order], constructionTarget=new), note


FLOOD_ANCHOR = (72, 10)  # the first extent point sits this far left of and above the flood centre


def _flood_move(spec, rng):
    old = LABELS.index(spec["constructionTarget"])
    road = rng.choice([i for i in range(len(spec["roads"])) if i != old])
    cx, cy = spec["extent"][0][0] + FLOOD_ANCHOR[0], spec["extent"][0][1] + FLOOD_ANCHOR[1]
    nx, ny = spec["roads"][road][rng.choice((2, 3, 4))]
    extent = [[x - cx + nx, y - cy + ny] for x, y in spec["extent"]]
    return dict(spec, extent=extent, constructionTarget=LABELS[road]), \
        f"The same flood outline is placed over another road, so the answer moves from {LABELS[old]} to {LABELS[road]}."


CHEST_MIDLINE = 340
CHEST_ROWS = (174, 278)


def _chest_side(spec, rng):
    new = "B" if spec["constructionTarget"] == "A" else "A"
    return dict(spec, cx=2 * CHEST_MIDLINE - spec["cx"], constructionTarget=new), \
        f"The insert is placed in the other lung field, so the answer moves from {spec['constructionTarget']} to {new}."


def _chest_height(spec, rng):
    return dict(spec, cy=sum(CHEST_ROWS) - spec["cy"]), \
        "The insert is moved up or down within the same lung field. The answer stays the same."


def _river_feet(spec, rng):
    return dict(spec, units="ft"), "The same gauge with its scale in feet. The water and the mark have not moved."


def _river_level(spec, rng):
    reaches = spec["level"] >= spec["threshold"]
    level = spec["threshold"] - 3 if reaches else spec["threshold"] + 2
    old, new = ("Yes", "No") if reaches else ("No", "Yes")
    return dict(spec, level=level), \
        f"The water is redrawn at {level / 10:.1f} m, so the answer moves from {old} to {new}."


def _chart_swap(spec, rng):
    if spec["questionType"] != "comparison":
        return None
    return dict(spec, series=list(reversed(spec["series"]))), \
        "Series colours and legend order swapped. The answer stays the same."


def _table_transpose(spec, rng):
    if spec["questionType"] != "cell-lookup":
        return None
    out = dict(spec, rowHeaders=spec["colHeaders"], colHeaders=spec["rowHeaders"],
               cells=[list(column) for column in zip(*spec["cells"])],
               targetRow=spec["targetCol"], targetCol=spec["targetRow"])
    out["question"] = (f"What value appears in row '{out['rowHeaders'][out['targetRow']]}' "
                       f"under column '{out['colHeaders'][out['targetCol']]}'?")
    return out, "Rows and columns exchanged. The same cell answers the question."


def _table_rows(spec, rng):
    if spec["questionType"] == "schedule-free":
        return None
    order = _permutation(rng, len(spec["rowHeaders"]))
    out = dict(spec, rowHeaders=[spec["rowHeaders"][i] for i in order], cells=[spec["cells"][i] for i in order])
    if "targetRow" in spec:
        out["targetRow"] = order.index(spec["targetRow"])
    return out, "Rows shuffled. The answer stays the same."


def _table_columns(spec, rng):
    if spec["questionType"] == "cell-lookup":
        return None
    order = _permutation(rng, len(spec["colHeaders"]))
    out = dict(spec, colHeaders=[spec["colHeaders"][i] for i in order],
               cells=[[row[i] for i in order] for row in spec["cells"]])
    noun = "Rooms" if spec["questionType"] == "schedule-free" else "Columns"
    return out, f"{noun} reordered. The answer stays the same."


def _vehicle_flip(spec, rng):
    return dict(spec, facing="right"), "The car is redrawn facing right. The wheelbase is the same length."


def _circuit_pins(spec, rng):
    order = _permutation(rng, len(spec["paths"]))
    pins = [row["pin"] for row in spec["paths"]]
    paths = [dict(row, pin=pins[order[i]]) for i, row in enumerate(spec["paths"])]
    target = next(row["ref"] for row in paths if row["pin"] == spec["pin"])
    if target == spec["target"]:
        note = "Resistors moved to other pins. The answer stays the same."
    else:
        note = f"Resistors moved to other pins, so the answer moves from {spec['target']} to {target}."
    return dict(spec, paths=sorted(paths, key=lambda row: row["pin"]), target=target), note


def _inventory_sorted(spec, rng):
    rows = sorted(spec["rows"], key=lambda row: row["sku"])
    if rows == spec["rows"]:
        rows = list(reversed(rows))
    return dict(spec, rows=rows), "Same stock lines in SKU order. The answer stays the same."


def _grid_turn(spec, rng):
    n = spec["size"]

    def turn(cell):
        return [n - 1 - cell[0], n - 1 - cell[1]]
    qtype = spec["questionType"]
    if qtype == "grid-path":
        return dict(spec, walls=[turn(w) for w in spec["walls"]], start=turn(spec["start"]),
                    goal=turn(spec["goal"])), "The maze is turned half a turn and redrawn; S and G stay upright."
    if qtype == "grid-area":
        return dict(spec, shaded=[turn(c) for c in spec["shaded"]]), \
            "The shape is turned half a turn on the grid. Its area is unchanged."
    return dict(spec, matrix=list(reversed(spec["matrix"])), missing=[n - 1 - spec["missing"][0], spec["missing"][1]]), \
        "Rows flipped top to bottom. The mirror line and the answer are unchanged."


def _grid_reflect(spec, rng):
    n = spec["size"]
    qtype = spec["questionType"]
    if qtype == "grid-path":
        def swap(cell):
            return [cell[1], cell[0]]
        return dict(spec, walls=[swap(w) for w in spec["walls"]], start=swap(spec["start"]),
                    goal=swap(spec["goal"])), "The maze is reflected across its diagonal. The answer is unchanged."
    if qtype == "grid-area":
        cells = [list(c) for c in spec["shaded"]]
        right = n - 1 - max(c[1] for c in cells)
        down = n - 1 - max(c[0] for c in cells)
        if right:
            moved = [[r, c + right] for r, c in cells]
        elif down:
            moved = [[r + down, c] for r, c in cells]
        else:
            return None
        return dict(spec, shaded=moved), "The shape is moved to another part of the grid. Its area is unchanged."
    return dict(spec, matrix=[list(reversed(row)) for row in spec["matrix"]],
                missing=[spec["missing"][0], n - 1 - spec["missing"][1]]), \
        "Mirrored left to right; the '?' moves to the other side and needs the same colour."


def _flow_mirror(spec, rng):
    nodes = [dict(node, x=spec["width"] - node["x"]) for node in spec["nodes"]]
    return dict(spec, nodes=nodes), "The flowchart is redrawn right to left. Every arrow and label is unchanged."


def _scene_mirror(spec, rng):
    objects = [dict(o, x=spec["width"] - o["x"]) for o in spec["objects"]]
    if spec["questionType"] == "relative-position" and spec["direction"] in ("left", "right"):
        note = "Objects mirrored left to right, so a different object is now farthest that way."
    else:
        note = "Objects mirrored left to right. The answer stays the same."
    return dict(spec, objects=objects), note


def _scene_flip(spec, rng):
    objects = [dict(o, y=540 - o["y"]) for o in spec["objects"]]
    if spec["questionType"] == "relative-position" and spec["direction"] in ("top", "bottom"):
        note = "Objects flipped top to bottom (shapes stay upright), so a different object wins."
    else:
        note = "Objects flipped top to bottom; shapes stay upright. The answer stays the same."
    return dict(spec, objects=objects), note


def _letters_moved(field, noun):
    def apply(spec, rng):
        order = _permutation(rng, len(spec[field]))
        out = dict(spec, **{field: [spec[field][i] for i in order]})
        old = LABELS.index(spec["constructionTarget"])
        out["constructionTarget"] = LABELS[order.index(old)]
        return out, f"{noun} reordered, so the answer moves from {spec['constructionTarget']} to {out['constructionTarget']}."
    return apply


def _cold_reverse(spec, rng):
    return dict(spec, values=list(reversed(spec["values"]))), \
        "The log is drawn in reverse order. The longest warm spell is unchanged."


def _ecg_reverse(spec, rng):
    return dict(spec, peaks=sorted(682 - p for p in spec["peaks"]), window=sorted(682 - w for w in spec["window"])), \
        "The strip is redrawn in reverse. The same peaks sit between the markers."


def _access_swap(spec, rng):
    return dict(spec, widths=spec["widths"][2:] + spec["widths"][:2], steps=(spec["steps"] + 2) % 4), \
        "Upper and lower routes swapped. The answer stays the same."


# Answer-changing redraws. Each changes one visible fact, so a model that reads the image must change its answer.

def _bar_winner(spec, rng):
    if spec["questionType"] not in ("bar-comparison", "pie-share"):
        return None
    key = "shares" if spec["questionType"] == "pie-share" else "values"
    values = spec[key]
    top = values.index(max(values))
    other = rng.choice([i for i in range(len(values)) if values[i] != values[top]])
    swapped = list(values)
    swapped[top], swapped[other] = swapped[other], swapped[top]
    what = "slice" if key == "shares" else "bar"
    return dict(spec, **{key: swapped}), \
        f"{spec['categories'][top]} and {spec['categories'][other]} swap values, so the largest {what} is now {spec['categories'][other]}."


def _chart_reverse(spec, rng):
    if spec["questionType"] != "trend":
        return None
    series = [dict(row, values=list(reversed(row["values"]))) for row in spec["series"]]
    return dict(spec, series=series), "The same values in reverse order, so the series now ends where it started."


def _chart_data_swap(spec, rng):
    if spec["questionType"] != "comparison":
        return None
    first, second = spec["series"]
    series = [dict(first, values=second["values"]), dict(second, values=first["values"])]
    return dict(spec, series=series), "The two series exchange their values, so the other series now has the higher peak."


def _candle_flip(spec, rng):
    if spec["questionType"] != "candlestick":
        return None
    bearish = [i for i, c in enumerate(spec["candles"]) if c["close"] < c["open"]]
    if not bearish:
        return None
    pick = rng.choice(bearish)
    candles = [dict(c, open=c["close"], close=c["open"]) if i == pick else c for i, c in enumerate(spec["candles"])]
    return dict(spec, candles=candles), \
        f"Session {spec['candles'][pick]['label']} now closes where it opened, so it turns bullish and the count goes up by one."


def _table_swap_cell(spec, rng):
    if spec["questionType"] != "cell-lookup":
        return None
    row, col = spec["targetRow"], spec["targetCol"]
    target = spec["cells"][row][col]
    others = [(r, c) for r, line in enumerate(spec["cells"]) for c, value in enumerate(line)
              if value != target and (r, c) != (row, col)]
    r, c = rng.choice(others)
    cells = [list(line) for line in spec["cells"]]
    cells[row][col], cells[r][c] = cells[r][c], cells[row][col]
    return dict(spec, cells=cells), "Two cells exchange values, so the asked cell now shows a different number."


def _table_swap_rows(spec, rng):
    if spec["questionType"] != "row-aggregate":
        return None
    totals = [sum(line) for line in spec["cells"]]
    top = totals.index(max(totals))
    other = rng.choice([i for i in range(len(totals)) if i != top])
    cells = [list(line) for line in spec["cells"]]
    cells[top], cells[other] = cells[other], cells[top]
    return dict(spec, cells=cells), \
        f"{spec['rowHeaders'][top]} and {spec['rowHeaders'][other]} exchange their values, so the highest total moves."


def _grid_remove_tile(spec, rng):
    if spec["questionType"] != "grid-area":
        return None
    cells = [tuple(c) for c in spec["shaded"]]
    order = list(range(len(cells)))
    rng.shuffle(order)
    for index in order:
        rest = [c for i, c in enumerate(cells) if i != index]
        seen, frontier = {rest[0]}, [rest[0]]
        while frontier:
            r, c = frontier.pop()
            for step in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if step in rest and step not in seen:
                    seen.add(step)
                    frontier.append(step)
        if len(seen) == len(rest):
            return dict(spec, shaded=[list(c) for c in rest]), "One shaded tile is removed, so the area is one less."
    return None


GRID_COLOURS = ("Teal", "Coral", "Amber", "Blue")


def _grid_recolour(spec, rng):
    if spec["questionType"] != "grid-symmetry":
        return None
    n = spec["size"]
    row, col = spec["missing"]
    old = spec["matrix"][row][n - 1 - col]
    new = rng.choice([c for c in GRID_COLOURS if c != old])
    matrix = [list(line) for line in spec["matrix"]]
    matrix[row][n - 1 - col] = new
    return dict(spec, matrix=matrix, expectedMirrorColor=new), \
        f"The mirror cell of '?' is repainted {new}, so the colour needed at '?' changes from {old} to {new}."


def _scene_remove(spec, rng):
    if spec["questionType"] != "counting":
        return None
    matching = [o for o in spec["objects"] if o["color"] == spec["targetColor"] and o["shape"] == spec["targetShape"]]
    if len(matching) < 2:
        return None
    gone = rng.choice(matching)["id"]
    return dict(spec, objects=[o for o in spec["objects"] if o["id"] != gone]), \
        f"One {spec['targetColor'].lower()} {spec['targetShape']} is removed, so the count drops by one."


def _network_rearrange(spec, rng):
    return _rearrange(spec), "The same devices and links drawn in a different layout. The answer stays the same."


def _network_link(spec, rng):
    if spec["questionType"] not in ("reachability", "failover-route") or spec.get("directed"):
        return None
    reachable = independent_bfs(spec)["reachable"]
    labels = {node["id"]: node["label"] for node in spec["nodes"]}
    candidates = [e["id"] for e in spec["edges"] if (e["status"] == "active") == reachable and not e.get("markedFailed")]
    rng.shuffle(candidates)
    for link in candidates:
        edges = [dict(e, status="failed" if reachable else "active") if e["id"] == link else e for e in spec["edges"]]
        changed = dict(spec, edges=edges)
        if independent_bfs(changed)["reachable"] != reachable:
            edge = next(e for e in spec["edges"] if e["id"] == link)
            state, old, new = ("down", "Yes", "No") if reachable else ("working", "No", "Yes")
            return changed, (f"The link between {labels[edge['from']]} and {labels[edge['to']]} is now {state}, "
                             f"so the answer moves from {old} to {new}.")
    return None


VIEWS = {
    "network-diagrams": [("rearranged", "Rearranged", _network_rearrange), ("link", "Link switched", _network_link)],
    "bar-pie-charts": [("horizontal", "Axes swapped", _bar_horizontal), ("rotated", "Rotated start", _pie_rotate),
                       ("reordered", "Reordered", _bar_reorder), ("winner", "Largest swapped", _bar_winner)],
    "financial-charts": [("bars", "As columns", _chart_bars), ("swapped", "Series swapped", _chart_swap),
                         ("ohlc", "OHLC bars", _candle_ohlc), ("sessions", "Sessions reordered", _candle_reorder),
                         ("reversed", "Time reversed", _chart_reverse), ("data-swapped", "Values exchanged", _chart_data_swap),
                         ("bullish", "One session flipped", _candle_flip)],
    "table-grids": [("transposed", "Transposed", _table_transpose), ("rows", "Rows shuffled", _table_rows),
                    ("columns", "Columns shuffled", _table_columns), ("cells", "Cells swapped", _table_swap_cell),
                    ("totals", "Row values swapped", _table_swap_rows)],
    "vehicle-blueprints": [("facing-right", "Facing right", _vehicle_flip), ("relabelled", "Relabelled", _relabel)],
    "house-blueprints": [("rooms", "Rooms reordered", _reorder_with_labels(("widths", "labels"))),
                         ("relabelled", "Relabelled", _relabel)],
    "cad-drawings": [("holes", "Holes reordered", _reorder_with_labels(("diameters", "labels"))),
                     ("relabelled", "Relabelled", _relabel)],
    "circuit-schematics": [("pins", "Pins reassigned", _circuit_pins)],
    "inventory-reports": [("sorted", "Sorted by SKU", _inventory_sorted)],
    "geometry-grids": [("turned", "Turned", _grid_turn), ("reflected", "Reflected", _grid_reflect),
                       ("tile", "One tile removed", _grid_remove_tile), ("recoloured", "Mirror recoloured", _grid_recolour)],
    "flowcharts": [("mirrored", "Right to left", _flow_mirror)],
    "object-scenes": [("mirrored", "Mirrored", _scene_mirror), ("flipped", "Flipped", _scene_flip),
                      ("removed", "One removed", _scene_remove)],
    "water-reports": [("samples", "Samples reordered", _letters_moved("values", "Samples"))],
    "air-stations": [("stations", "Stations reordered", _letters_moved("values", "Readings"))],
    "solar-thermal": [("panels", "Panels reordered", _letters_moved("values", "Panels"))],
    "inspection": [("sockets", "Sockets reordered", _letters_moved("installed", "Sockets"))],
    "cold-chain": [("reversed", "Time reversed", _cold_reverse)],
    "ecg-strips": [("reversed", "Time reversed", _ecg_reverse)],
    "access-plans": [("swapped", "Routes swapped", _access_swap)],
    "electricity": [("columns", "As columns", _power_columns)],
    "lab-reports": [("rows", "Rows swapped", _lab_rows), ("result", "New result", _lab_result)],
    "earthquakes": [("gain", "Gain halved", _quake_gain), ("shifted", "Shifted 10 s", _quake_shift)],
    "flood-maps": [("relabelled", "Roads relabelled", _flood_relabel), ("moved", "Flood moved", _flood_move)],
    "chest-phantoms": [("side", "Other side", _chest_side), ("height", "Moved vertically", _chest_height)],
    "river-gauges": [("feet", "In feet", _river_feet), ("level", "Level changed", _river_level)],
}


class _RawSpec:
    def __init__(self, raw: bytes):
        self.raw = raw

    def read_bytes(self) -> bytes:
        return self.raw


def _verify(spec: dict):
    if not check_layout(spec).get("passed"):
        return None
    try:
        evidence = verify_saved_graph(_RawSpec(json.dumps(spec, sort_keys=True).encode()))
        if spec.get("family") == "river-gauges":
            # The gauge's second verifier reads the waterline and the mark back from the PNG.
            buffer = io.BytesIO()
            buffer.name = "view.png"
            render_question(spec, buffer)
            buffer.seek(0)
            river_gauges.verify_png(buffer, evidence, spec)
    except (VerificationError, KeyError, ValueError, IndexError, StopIteration):
        return None
    return evidence if evidence.get("agreed") else None


def verified_answer(spec: dict) -> str | None:
    """The answer both solvers agree on for this spec, or None when it does not verify."""
    evidence = _verify(spec)
    return None if evidence is None else str(evidence.get("primaryAnswer", ""))


def _png(spec: dict) -> str:
    buffer = io.BytesIO()
    buffer.name = "view.png"  # renderers that save without a format infer PNG from the name
    render_question(spec, buffer)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def _question(spec: dict, original: str) -> str:
    """The question as the redrawn image prints it."""
    if spec.get("family") == "bar-pie-charts":
        return bar_pie_question(spec)
    return spec.get("question", original)


def build_views(task: dict) -> list[dict]:
    spec = task.get("diagram") or {}
    original = str(task.get("referenceAnswer", ""))
    views = []
    for view_id, label, transform in VIEWS.get(task.get("family"), []):
        try:
            result = transform(deepcopy(spec), random.Random(f"{task['id']}/{view_id}"))
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        if not result:
            continue
        changed, note = result
        evidence = _verify(changed)
        if evidence is None:
            continue
        try:
            image = _png(changed)
        except (KeyError, ValueError, TypeError, OSError):
            continue
        answer = str(evidence.get("primaryAnswer", ""))
        views.append({"id": view_id, "label": label, "note": note, "image": image,
                      "question": _question(changed, task.get("question", "")),
                      "answer": answer, "sameAnswer": answer.lower() == original.lower()})
    return views


REDRAW_MODE = "redraws"


def redraw_entries(tasks: list[dict]) -> list[tuple[dict, dict]]:
    """Every verified redraw of the given saved tasks, as (spec, link) pairs ready to be saved as tasks.

    The link records the original task, which redraw it is, and whether the verified answer is unchanged.
    """
    entries = []
    for task in tasks:
        spec = task.get("diagram") or {}
        for view_id, label, transform in VIEWS.get(task.get("family"), []):
            try:
                result = transform(deepcopy(spec), random.Random(f"{task['id']}/{view_id}"))
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            if not result:
                continue
            changed, note = result
            evidence = _verify(changed)
            if evidence is None:
                continue
            answer = str(evidence.get("primaryAnswer", ""))
            entries.append((changed, dict(originalTaskId=task["id"], view=view_id, label=label, note=note,
                                          originalAnswer=str(task.get("referenceAnswer", "")),
                                          sameAnswer=answer.lower() == str(task.get("referenceAnswer", "")).lower())))
    return entries


def redraw_question(spec: dict, question: str) -> str:
    return _question(spec, question)


def task_views(task: dict) -> list[dict]:
    """Verified display views for one saved task, cached per task."""
    task_id = task["id"]
    if task_id not in _CACHE:
        _CACHE[task_id] = build_views(task)
        if len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)
    _CACHE.move_to_end(task_id)
    return _CACHE[task_id]
