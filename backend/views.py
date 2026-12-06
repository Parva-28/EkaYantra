"""Family-aware display views: the same task data redrawn another way, then verified again.

Each view changes how a saved task is drawn (horizontal bars, a transposed table, a car
facing the other way) or reorders what the image shows. The view's answer key is derived
from the change itself, never from the solver, so the family's two verifiers still check
it independently. A view that fails the layout check or verification is not offered.
These views are for display only; no model was evaluated on them.
"""
from __future__ import annotations

import base64
import io
import json
import random
from collections import OrderedDict
from copy import deepcopy
from typing import Callable, Optional, Tuple

from .families.bar_pie import bar_pie_question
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
    if spec.get("source") or spec["questionType"] == "candlestick":
        return None
    return dict(spec, style="bars"), "Same values drawn as columns instead of a line."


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


VIEWS = {
    "bar-pie-charts": [("horizontal", "Axes swapped", _bar_horizontal), ("rotated", "Rotated start", _pie_rotate),
                       ("reordered", "Reordered", _bar_reorder)],
    "financial-charts": [("bars", "As columns", _chart_bars), ("swapped", "Series swapped", _chart_swap)],
    "table-grids": [("transposed", "Transposed", _table_transpose), ("rows", "Rows shuffled", _table_rows),
                    ("columns", "Columns shuffled", _table_columns)],
    "vehicle-blueprints": [("facing-right", "Facing right", _vehicle_flip), ("relabelled", "Relabelled", _relabel)],
    "house-blueprints": [("rooms", "Rooms reordered", _reorder_with_labels(("widths", "labels"))),
                         ("relabelled", "Relabelled", _relabel)],
    "cad-drawings": [("holes", "Holes reordered", _reorder_with_labels(("diameters", "labels"))),
                     ("relabelled", "Relabelled", _relabel)],
    "circuit-schematics": [("pins", "Pins reassigned", _circuit_pins)],
    "inventory-reports": [("sorted", "Sorted by SKU", _inventory_sorted)],
    "geometry-grids": [("turned", "Turned", _grid_turn), ("reflected", "Reflected", _grid_reflect)],
    "flowcharts": [("mirrored", "Right to left", _flow_mirror)],
    "object-scenes": [("mirrored", "Mirrored", _scene_mirror), ("flipped", "Flipped", _scene_flip)],
    "water-reports": [("samples", "Samples reordered", _letters_moved("values", "Samples"))],
    "air-stations": [("stations", "Stations reordered", _letters_moved("values", "Readings"))],
    "solar-thermal": [("panels", "Panels reordered", _letters_moved("values", "Panels"))],
    "inspection": [("sockets", "Sockets reordered", _letters_moved("installed", "Sockets"))],
    "cold-chain": [("reversed", "Time reversed", _cold_reverse)],
    "ecg-strips": [("reversed", "Time reversed", _ecg_reverse)],
    "access-plans": [("swapped", "Routes swapped", _access_swap)],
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
    except (VerificationError, KeyError, ValueError, IndexError, StopIteration):
        return None
    return evidence if evidence.get("agreed") else None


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


def task_views(task: dict) -> list[dict]:
    """Verified display views for one saved task, cached per task."""
    task_id = task["id"]
    if task_id not in _CACHE:
        _CACHE[task_id] = build_views(task)
        if len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)
    _CACHE.move_to_end(task_id)
    return _CACHE[task_id]
