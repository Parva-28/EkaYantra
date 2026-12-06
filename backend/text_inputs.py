"""The facts an image shows, written as plain text, for the text-only condition.

A model that answers correctly from this text but wrongly from the image could reason about the
facts but did not read them from the picture. Only families whose data maps directly onto what the
image prints are described; the rest return None. No answer field (construction targets, expected
colours, reference answers) is ever included.
"""
from __future__ import annotations

TEXT_ONLY = "text-only"
PREAMBLE = "No image is provided. The image for this question was drawn from the data below.\n\n"


def _network(spec):
    labels = {n["id"]: n["label"] for n in spec["nodes"]}
    directed = spec.get("directed", False)
    lines = ["Devices: " + ", ".join(labels[n["id"]] for n in spec["nodes"]) + ".",
             "Links (" + ("one-way, in the direction shown" if directed else "two-way") + "):"]
    for edge in spec["edges"]:
        arrow = " → " if directed else " — "
        state = "active (solid)" if edge["status"] == "active" else "inactive (dashed, unusable)"
        if edge.get("markedFailed"):
            state = "the newly failed connection (marked, unusable)"
        latency = f", {edge['label']}" if edge.get("label") and edge["status"] == "active" else ""
        lines.append(f"- {labels[edge['from']]}{arrow}{labels[edge['to']]}: {state}{latency}")
    return "\n".join(lines)


def _bar_pie(spec):
    if spec["questionType"] == "pie-share":
        rows = [f"- {name}: {share}% of the pie" for name, share in zip(spec["categories"], spec["shares"])]
        return f"Pie chart '{spec['title']}':\n" + "\n".join(rows)
    rows = [f"- {name}: {value}" for name, value in zip(spec["categories"], spec["values"])]
    return f"Bar chart '{spec['title']}' (bar lengths):\n" + "\n".join(rows)


def _chart(spec):
    if spec["questionType"] == "candlestick":
        rows = [f"- {c['label']}: open {c['open']}, high {c['high']}, low {c['low']}, close {c['close']}" for c in spec["candles"]]
        return f"Candlestick chart '{spec['title']}', one row per session:\n" + "\n".join(rows)
    lines = [f"Line chart '{spec['title']}', periods {', '.join(spec['labels'])}."]
    for series in spec["series"]:
        lines.append(f"- {series['name']}: " + ", ".join(str(v) for v in series["values"]))
    if "threshold" in spec:
        lines.append(f"Dashed target line at {spec['threshold']}.")
    return "\n".join(lines)


def _table(spec):
    header = " | ".join([""] + [str(h) for h in spec["colHeaders"]])
    rows = [" | ".join([str(name)] + [str(v) for v in line]) for name, line in zip(spec["rowHeaders"], spec["cells"])]
    return f"Table '{spec['title']}':\n" + "\n".join([header] + rows)


def _grid(spec):
    n = spec["size"]
    kind = spec["questionType"]
    if kind == "grid-symmetry":
        rows = [" ".join(line) for line in spec["matrix"]]
        return (f"A {n}x{n} grid of coloured tiles, rows from top to bottom, with a vertical dashed mirror line "
                "down the middle. '?' marks the missing tile.\n" + "\n".join(rows))
    cells = [["." for _ in range(n)] for _ in range(n)]
    if kind == "grid-path":
        for r, c in spec["walls"]:
            cells[r][c] = "#"
        cells[spec["start"][0]][spec["start"][1]] = "S"
        cells[spec["goal"][0]][spec["goal"][1]] = "G"
        legend = "'#' is a blocked tile, '.' an open white tile, S the start and G the goal"
    else:
        for r, c in spec["shaded"]:
            cells[r][c] = "#"
        legend = "'#' is a shaded blue tile and '.' an empty tile"
    return f"A {n}x{n} grid, rows from top to bottom; {legend}.\n" + "\n".join(" ".join(line) for line in cells)


def _flowchart(spec):
    names = {node["id"]: node["label"] for node in spec["nodes"]}
    lines = ["Boxes: " + "; ".join(f"{node['label']} ({node['kind']})" for node in spec["nodes"]) + ".", "Arrows:"]
    for edge in spec["edges"]:
        branch = f" [{edge['label']}]" if edge.get("label") else ""
        lines.append(f"- {names[edge['from']]}{branch} → {names[edge['to']]}")
    return "\n".join(lines)


def _scene(spec):
    lines = [f"A {spec['width']}x{spec['height']} pixel scene. x grows to the right and y grows downward. "
             "Objects are listed in drawing order; a later object is drawn on top of an earlier one where they overlap."]
    for obj in sorted(spec["objects"], key=lambda o: o.get("zIndex", 0)):
        lines.append(f"- {obj['color']} {obj['shape']}, centre ({obj['x']}, {obj['y']}), size {obj['size']} px")
    return "\n".join(lines)


def _lab(spec):
    return ("Laboratory report:\n"
            f"- Sodium: {spec['sodium']} mmol/L, reference interval 135 - 145\n"
            f"- Potassium: {spec['result']} mmol/L, reference interval {spec['low']} - {spec['high']}")


def _river(spec):
    feet = spec.get("units") == "ft"
    scale = 3.28084 if feet else 1
    unit = "ft" if feet else "m"
    return (f"River gauge at station {spec['station']}. The water surface is at {spec['level'] / 10 * scale:.1f} {unit}. "
            f"The threshold mark is at {spec['threshold'] / 10 * scale:.1f} {unit}.")


DESCRIBERS = {
    "network-diagrams": _network, "bar-pie-charts": _bar_pie, "financial-charts": _chart, "table-grids": _table,
    "geometry-grids": _grid, "flowcharts": _flowchart, "object-scenes": _scene, "lab-reports": _lab,
    "river-gauges": _river,
}


def describe(task: dict) -> str | None:
    """The task's visible facts as text, or None when the family has no faithful text form."""
    describer = DESCRIBERS.get(task.get("family"))
    if describer is None or task.get("configuration", {}).get("mode") == "monthly-sales":
        return None
    return describer(task["diagram"])


def supports(family: str) -> bool:
    return family in DESCRIBERS
