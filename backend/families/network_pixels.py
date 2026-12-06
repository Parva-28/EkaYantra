"""A third network verifier that reads the answer back from the rendered PNG alone.

NetworkX and the separate BFS both read the saved graph, so their agreement shows the data and the
code are consistent. It does not show that the picture a model receives says the same thing. This
reader never sees the graph: it finds the device boxes by their fill colour, identifies Computer A
and Server B by matching the renderer's own glyphs, classifies the stroke between each pair of
neighbouring boxes as solid (active), dashed (inactive) or absent, and runs its own search over the
links it found. It supports the undirected reachability and failover questions.

    python -m backend.families.network_pixels   # read every saved network PNG and compare with its key
"""
from __future__ import annotations

from collections import deque
from io import BytesIO
from math import hypot
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from .networks import INACTIVE, INK, MARKED_FAILURE, NODE_H, NODE_W, font, independent_bfs

FILL = ImageColor.getrgb("#f1f5f9")
INK_RGB = ImageColor.getrgb(INK)
DOWN = {ImageColor.getrgb(INACTIVE), ImageColor.getrgb(MARKED_FAILURE)}
STRIDE = 3
# Half-width and half-height of the box at a link's midpoint that may hold a latency badge (60 x 26) or a failure marker.
BADGE = (32, 16)
MIN_SAMPLES = 10
SUPPORTED = ("reachability", "failover-route")


class PixelReadError(ValueError):
    pass


def _boxes(pixels, size):
    """Device boxes: connected regions of the box fill colour, found on a coarse grid."""
    width, height = size
    seen = set()
    boxes = []
    for y in range(0, height, STRIDE):
        for x in range(0, width, STRIDE):
            if (x, y) in seen or pixels[x, y] != FILL:
                continue
            queue, region = deque([(x, y)]), []
            seen.add((x, y))
            while queue:
                cx, cy = queue.popleft()
                region.append((cx, cy))
                for nx, ny in ((cx + STRIDE, cy), (cx - STRIDE, cy), (cx, cy + STRIDE), (cx, cy - STRIDE)):
                    if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen and pixels[nx, ny] == FILL:
                        seen.add((nx, ny))
                        queue.append((nx, ny))
            xs, ys = [p[0] for p in region], [p[1] for p in region]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            if abs(w - NODE_W) <= 16 and abs(h - NODE_H) <= 16:
                boxes.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    return boxes


def _glyphs(text):
    """The ink mask of a label exactly as the renderer draws it, centred in a 140 x 31 crop."""
    image = Image.new("RGB", (140, 31), FILL)
    ImageDraw.Draw(image).text((70, 15), text, font=font(), fill=INK, anchor="mm")
    return {(x, y) for y in range(31) for x in range(140) if image.getpixel((x, y)) == INK_RGB}


SHIFT = 3  # box centres found on the coarse grid can be off by a few pixels


def _match(pixels, centre, template):
    """Best overlap between a label template and the ink near a box centre, over small shifts."""
    left, top = round(centre[0]) - 70, round(centre[1]) - 15
    ink = {(x, y) for y in range(-SHIFT, 31 + SHIFT) for x in range(-SHIFT, 140 + SHIFT)
           if pixels[left + x, top + y] == INK_RGB}
    best = 0.0
    for dx in range(-SHIFT, SHIFT + 1):
        for dy in range(-SHIFT, SHIFT + 1):
            window = {(x - dx, y - dy) for x, y in ink if 0 <= x - dx < 140 and 0 <= y - dy < 31}
            union = len(window | template)
            best = max(best, len(window & template) / union if union else 0.0)
    return best


def _inside(point, box):
    return abs(point[0] - box[0]) <= NODE_W / 2 + 4 and abs(point[1] - box[1]) <= NODE_H / 2 + 4


def _link(pixels, a, b, boxes):
    """'active', 'down' or None for the straight stroke between two box centres."""
    length = hypot(b[0] - a[0], b[1] - a[1])
    middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    samples = ink = down = 0
    for step in range(int(length)):
        t = step / length
        point = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        near_middle = abs(point[0] - middle[0]) <= BADGE[0] and abs(point[1] - middle[1]) <= BADGE[1]
        if _inside(point, a) or _inside(point, b) or near_middle:
            continue
        if any(_inside(point, other) for other in boxes if other not in (a, b)):
            return None  # the segment crosses another device, so these two are not neighbours
        colour = pixels[round(point[0]), round(point[1])]
        samples += 1
        ink += colour == INK_RGB
        down += colour in DOWN
    if samples < MIN_SAMPLES:
        return None
    if ink / samples >= 0.9:
        return "active"
    # Inactive links are drawn in their own colour, so colour decides; the dash phase can cover most of a short link.
    if down / samples >= 0.35 and ink == 0:
        return "down"
    return None


def read_network_png(png: bytes | str | Path) -> dict:
    """Recover devices, links and the reachability answer from the image alone."""
    source = BytesIO(png) if isinstance(png, bytes) else png
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    pixels = image.load()
    boxes = _boxes(pixels, image.size)
    if len(boxes) < 2:
        raise PixelReadError("Fewer than two device boxes were found in the image.")
    roles = {}
    for name in ("Computer A", "Server B"):
        template = _glyphs(name)
        scored = sorted(((_match(pixels, box, template), box) for box in boxes), reverse=True)
        if scored[0][0] < 0.9 or (len(scored) > 1 and scored[1][0] >= 0.9):
            raise PixelReadError(f"Could not find exactly one box labelled {name}.")
        roles[name] = scored[0][1]
    links = []
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            state = _link(pixels, a, b, boxes)
            if state:
                links.append((a, b, state))
    neighbours = {box: [] for box in boxes}
    for a, b, state in links:
        if state == "active":
            neighbours[a].append(b)
            neighbours[b].append(a)
    start, goal = roles["Computer A"], roles["Server B"]
    seen, queue = {start}, deque([start])
    while queue:
        for nxt in neighbours[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return dict(devices=len(boxes), activeLinks=sum(s == "active" for *_, s in links),
                downLinks=sum(s == "down" for *_, s in links), answer="Yes" if goal in seen else "No")


def check_against_graph(graph: dict, png) -> list[str]:
    """Problems found when the pixel reading is compared with the saved graph (empty when they agree)."""
    if graph.get("directed") or graph.get("questionType", "reachability") not in SUPPORTED:
        return []
    try:
        reading = read_network_png(png)
    except PixelReadError as error:
        return [str(error)]
    expected_active = sum(e["status"] == "active" for e in graph["edges"])
    expected_down = len(graph["edges"]) - expected_active
    problems = []
    if reading["devices"] != len(graph["nodes"]):
        problems.append(f"Pixels show {reading['devices']} devices; the graph has {len(graph['nodes'])}.")
    if (reading["activeLinks"], reading["downLinks"]) != (expected_active, expected_down):
        problems.append(f"Pixels show {reading['activeLinks']} active and {reading['downLinks']} inactive links; "
                        f"the graph has {expected_active} and {expected_down}.")
    truth = "Yes" if independent_bfs(graph)["reachable"] else "No"
    if reading["answer"] != truth:
        problems.append(f"The pixels answer {reading['answer']}; the graph answers {truth}.")
    return problems


def audit(store) -> dict:
    """Read every saved undirected reachability or failover PNG and compare it with its saved graph and key."""
    checked, failures = 0, []
    for task in store.tasks():
        graph = task.get("diagram") or {}
        if task.get("family") != "network-diagrams" or graph.get("directed") \
                or task.get("questionType") not in SUPPORTED:
            continue
        path = store.images / f"{task['id']}.png"
        if not path.is_file():
            continue
        checked += 1
        problems = check_against_graph(graph, path)
        if not problems and read_network_png(path)["answer"] != task["referenceAnswer"]:
            problems = [f"The pixels answer differs from the saved key {task['referenceAnswer']}."]
        if problems:
            failures.append(dict(taskId=task["id"], problems=problems))
    return dict(checked=checked, agreed=checked - len(failures), failures=failures)


def main():
    from ..storage import Store
    store = Store(Path(__file__).resolve().parents[1] / "data")
    result = audit(store)
    print(f"Read {result['checked']} network PNGs from pixels alone. {result['agreed']} match their saved graph and key.")
    for failure in result["failures"][:20]:
        print(failure["taskId"], "; ".join(failure["problems"]))


if __name__ == "__main__":
    main()
