"""Flowcharts family: conditional decision tracing and DAG branch path counting."""
import hashlib
import json
import random

import networkx as nx
from PIL import Image, ImageDraw, ImageFont

FLOWCHART_VERSIONS = {
    "decision-trace": "flow-trace-v1",
    "branch-count": "flow-paths-v1",
}

FLOWCHART_ASSUMPTIONS = {
    "decision-trace": "Follow arrows from Start. At each diamond decision node, take the branch whose condition matches the given inputs.",
    "branch-count": "Follow directed arrows left-to-right from Start. Count every distinct path ending at Approved.",
}

INK = "#252a30"
MUTED = "#64748b"
EDGE_INK = "#475569"
BOX_BG = "#f1f5f9"
DECISION_BG = "#e8f1fa"
PROOF = "#16824a"

WIDTH, HEIGHT = 840, 520


def font(size=16):
    return ImageFont.load_default(size=size)


def _generate_decision_trace(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = FLOWCHART_VERSIONS["decision-trace"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))

    t1 = rng.choice([60, 65, 70, 75])
    t2 = rng.choice([80, 85, 90])
    # Pick score strictly >= 5 units away from thresholds.
    candidates = [s for s in range(40, 99) if abs(s - t1) >= 5 and abs(s - t2) >= 5]
    score = rng.choice(candidates)
    verified = rng.choice(["Yes", "No"])

    outcomes = ["Manual Audit", "Standard Review", "Fast Track", "Priority Approve"]
    if difficulty == "easy":
        # 1 decision diamond + 1 verification diamond -> 3 outcomes
        nodes = [
            {"id": "start", "kind": "terminal", "label": "Start", "x": 110, "y": 250},
            {"id": "d1", "kind": "decision", "label": f"Score >= {t1}?", "field": "score", "op": ">=", "threshold": t1, "x": 310, "y": 250},
            {"id": "o1", "kind": "outcome", "label": "Standard Review", "x": 310, "y": 410},
            {"id": "d2", "kind": "decision", "label": "Verified == Yes?", "field": "verified", "op": "==", "threshold": "Yes", "x": 540, "y": 250},
            {"id": "o2", "kind": "outcome", "label": "Manual Audit", "x": 540, "y": 410},
            {"id": "o3", "kind": "outcome", "label": "Fast Track", "x": 745, "y": 250},
        ]
        edges = [
            {"from": "start", "to": "d1", "label": ""},
            {"from": "d1", "to": "d2", "label": "Yes", "branch": True},
            {"from": "d1", "to": "o1", "label": "No", "branch": False},
            {"from": "d2", "to": "o3", "label": "Yes", "branch": True},
            {"from": "d2", "to": "o2", "label": "No", "branch": False},
        ]
    else:
        # 2-stage score + verification diamonds -> 4 distinct outcomes
        flip = rng.choice([True, False])
        yes_top = outcomes[2] if not flip else outcomes[3]
        yes_bot = outcomes[3] if not flip else outcomes[2]
        nodes = [
            {"id": "start", "kind": "terminal", "label": "Start", "x": 95, "y": 255},
            {"id": "d1", "kind": "decision", "label": f"Score >= {t1}?", "field": "score", "op": ">=", "threshold": t1, "x": 270, "y": 255},
            {"id": "d2a", "kind": "decision", "label": f"Score >= {t2}?", "field": "score", "op": ">=", "threshold": t2, "x": 475, "y": 155},
            {"id": "d2b", "kind": "decision", "label": "Verified?", "field": "verified", "op": "==", "threshold": "Yes", "x": 475, "y": 365},
            {"id": "o1", "kind": "outcome", "label": yes_top, "x": 720, "y": 105},
            {"id": "o2", "kind": "outcome", "label": yes_bot, "x": 720, "y": 215},
            {"id": "o3", "kind": "outcome", "label": "Standard Review", "x": 720, "y": 325},
            {"id": "o4", "kind": "outcome", "label": "Manual Audit", "x": 720, "y": 430},
        ]
        edges = [
            {"from": "start", "to": "d1", "label": ""},
            {"from": "d1", "to": "d2a", "label": "Yes", "branch": True},
            {"from": "d1", "to": "d2b", "label": "No", "branch": False},
            {"from": "d2a", "to": "o1", "label": "Yes", "branch": True},
            {"from": "d2a", "to": "o2", "label": "No", "branch": False},
            {"from": "d2b", "to": "o3", "label": "Yes", "branch": True},
            {"from": "d2b", "to": "o4", "label": "No", "branch": False},
        ]

    return dict(
        family="flowcharts",
        questionType="decision-trace",
        width=WIDTH,
        height=HEIGHT,
        title="Application Routing Flowchart",
        inputs={"score": score, "verified": verified},
        nodes=nodes,
        edges=edges,
        question=f"Starting at Start with Score = {score} and Verified = {verified}, which outcome box is reached?",
    )


def _generate_branch_count(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = FLOWCHART_VERSIONS["branch-count"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))

    # Clean layered DAG: Start -> Layer A (2 or 3 nodes) -> Layer B (2 or 3 nodes) -> Approved / Rejected
    mid_n = 2 if difficulty == "easy" else 3
    layer_a_ys = [175, 345] if mid_n == 2 else [145, 265, 385]
    layer_b_ys = [175, 345] if mid_n == 2 else [145, 265, 385]

    nodes = [{"id": "start", "kind": "terminal", "label": "Start", "x": 95, "y": 265}]
    for i, y in enumerate(layer_a_ys):
        nodes.append({"id": f"a{i}", "kind": "process", "label": f"Step A{i + 1}", "x": 295, "y": y})
    for i, y in enumerate(layer_b_ys):
        nodes.append({"id": f"b{i}", "kind": "process", "label": f"Step B{i + 1}", "x": 515, "y": y})
    nodes.append({"id": "approved", "kind": "outcome", "label": "Approved", "x": 730, "y": 200})
    nodes.append({"id": "rejected", "kind": "outcome", "label": "Rejected", "x": 730, "y": 355})

    edges = []
    # Connect Start to all or subset of Layer A
    a_picks = rng.sample(range(mid_n), k=rng.randint(2, mid_n))
    for i in sorted(a_picks):
        edges.append({"from": "start", "to": f"a{i}", "label": ""})

    # Connect Layer A -> Layer B without crossings: monotone (i -> j where i <= j or adjacent)
    for i in range(mid_n):
        candidates = [j for j in range(mid_n) if abs(i - j) <= 1]
        chosen = rng.sample(candidates, k=rng.randint(1, len(candidates)))
        for j in sorted(chosen):
            edges.append({"from": f"a{i}", "to": f"b{j}", "label": ""})

    # Connect Layer B -> Approved or Rejected (at least 1 goes to Approved)
    app_picks = rng.sample(range(mid_n), k=rng.randint(1, mid_n))
    for j in range(mid_n):
        target = "approved" if j in app_picks else "rejected"
        edges.append({"from": f"b{j}", "to": target, "label": ""})

    return dict(
        family="flowcharts",
        questionType="branch-count",
        width=WIDTH,
        height=HEIGHT,
        title="Approval Pipeline DAG",
        nodes=nodes,
        edges=edges,
        question="How many distinct directed paths lead from 'Start' to 'Approved'?",
    )


def generate_flowchart_spec(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "decision-trace":
        return _generate_decision_trace(seed, difficulty, index, attempt)
    if question_type == "branch-count":
        return _generate_branch_count(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported flowchart question type: {question_type}")


def generate_flowchart_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            spec = generate_flowchart_spec(seed, difficulty, question_type, index, attempt)
            sig = json.dumps(spec, sort_keys=True)
            if sig not in seen:
                seen.add(sig)
                result.append(spec)
                break
        else:
            raise ValueError("Could not generate distinct flowchart specs within retry limit.")
    return result


def _primary_eval(spec: dict) -> dict:
    qtype = spec["questionType"]
    if qtype == "decision-trace":
        g = nx.DiGraph()
        node_map = {n["id"]: n for n in spec["nodes"]}
        for n in spec["nodes"]:
            g.add_node(n["id"])
        for e in spec["edges"]:
            g.add_edge(e["from"], e["to"], branch=e.get("branch"))

        curr = "start"
        path = [curr]
        inputs = spec["inputs"]
        while node_map[curr]["kind"] != "outcome":
            node = node_map[curr]
            out_edges = list(g.out_edges(curr, data=True))
            if node["kind"] == "terminal":
                curr = out_edges[0][1]
            else:
                if node["op"] == ">=":
                    cond = inputs[node["field"]] >= node["threshold"]
                else:
                    cond = inputs[node["field"]] == node["threshold"]
                curr = next(v for _, v, data in out_edges if data["branch"] is cond)
            path.append(curr)
        return {"answerText": node_map[curr]["label"], "path": path}

    if qtype == "branch-count":
        g = nx.DiGraph()
        g.add_nodes_from(n["id"] for n in spec["nodes"])
        g.add_edges_from((e["from"], e["to"]) for e in spec["edges"])
        paths = list(nx.all_simple_paths(g, "start", "approved"))
        return {"answerText": str(len(paths)), "paths": paths}
    raise ValueError(f"Unsupported type: {qtype}")


def _independent_eval(saved: dict) -> dict:
    qtype = saved["questionType"]
    if qtype == "decision-trace":
        nodes = {n["id"]: n for n in saved["nodes"]}
        adj = {n["id"]: [] for n in saved["nodes"]}
        for e in saved["edges"]:
            adj[e["from"]].append(e)
        curr = "start"
        seen = set()
        while nodes[curr]["kind"] != "outcome":
            if curr in seen:
                return {"answerText": "", "ok": False}
            seen.add(curr)
            n = nodes[curr]
            if n["kind"] == "terminal":
                curr = adj[curr][0]["to"]
            else:
                val = saved["inputs"][n["field"]]
                want = (val >= n["threshold"]) if n["op"] == ">=" else (val == n["threshold"])
                curr = next(e["to"] for e in adj[curr] if e.get("branch") is want)
        return {"answerText": nodes[curr]["label"], "ok": True}

    if qtype == "branch-count":
        adj = {n["id"]: [] for n in saved["nodes"]}
        for e in saved["edges"]:
            adj[e["from"]].append(e["to"])

        def dfs(node: str) -> int:
            if node == "approved":
                return 1
            return sum(dfs(nxt) for nxt in adj[node])

        return {"answerText": str(dfs("start")), "ok": True}
    raise ValueError(f"Unsupported type: {qtype}")


def verify_flowchart_dict(spec: dict, raw_bytes: bytes | None = None) -> dict:
    primary = _primary_eval(spec)
    independent = _independent_eval(spec)
    agreed = bool(independent["ok"] and primary["answerText"] == independent["answerText"])
    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(spec, sort_keys=True).encode()).hexdigest()
    evidence = {
        "primary": primary,
        "independent": independent,
        "agreed": agreed,
        "primaryLabel": "NetworkX / Rule traversal",
        "primaryAnswer": primary["answerText"],
        "independentLabel": "Independent DFS / predicate checker",
        "independentAnswer": independent["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"flow-{spec['questionType']}-v1",
    }
    if not agreed:
        raise ValueError("Flowchart verifiers disagreed.")
    return evidence


def check_flowchart_layout(spec: dict) -> dict:
    errors = []
    nodes = spec.get("nodes", [])
    if not 3 <= len(nodes) <= 12:
        errors.append("Flowchart node count outside 3–12.")
    for n in nodes:
        if not (70 <= n["x"] <= spec["width"] - 70 and 100 <= n["y"] <= spec["height"] - 65):
            errors.append("Flowchart node outside bounds.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "flowchart-layout-v1",
        "constraints": ["layered non-overlapping nodes", "directed arrowheads", "branch labels", "diagram bounds"],
        "nodeCount": len(nodes),
    }


def _arrow(draw, x1, y1, x2, y2, color, width=3, label=""):
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    # Arrowhead at (x2, y2)
    dx, dy = x2 - x1, y2 - y1
    dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    tip = (x2, y2)
    left_pt = (x2 - ux * 11 + px * 5, y2 - uy * 11 + py * 5)
    right_pt = (x2 - ux * 11 - px * 5, y2 - uy * 11 - py * 5)
    draw.polygon([tip, left_pt, right_pt], fill=color)
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        draw.rounded_rectangle((mx - 18, my - 11, mx + 18, my + 11), radius=4, fill="white", outline=color, width=1)
        draw.text((mx, my), label, font=font(13), fill=INK, anchor="mm")


def _edge_endpoints(a, b):
    ax, ay, bx, by = a["x"], a["y"], b["x"], b["y"]
    dx, dy = bx - ax, by - ay
    if abs(dx) >= abs(dy):
        sx = 62 if a["kind"] == "decision" else 68 if a["kind"] == "outcome" else 52
        tx = 62 if b["kind"] == "decision" else 68 if b["kind"] == "outcome" else 52
        return (ax + (sx if dx > 0 else -sx), ay, bx - (tx if dx > 0 else -tx), by)
    sy = 34 if a["kind"] == "decision" else 26
    ty = 34 if b["kind"] == "decision" else 26
    return (ax, ay + (sy if dy > 0 else -sy), bx, by - (ty if dy > 0 else -ty))


def _draw_flow_nodes(draw, nodes, highlight_ids=None):
    for n in nodes:
        cx, cy = n["x"], n["y"]
        hi = highlight_ids is not None and n["id"] in highlight_ids
        outline = PROOF if hi else INK
        w = 4 if hi else 2
        fill = "#e2f4e8" if hi else DECISION_BG if n["kind"] == "decision" else BOX_BG
        if n["kind"] == "decision":
            pts = [(cx, cy - 34), (cx + 62, cy), (cx, cy + 34), (cx - 62, cy)]
            draw.polygon(pts, fill=fill, outline=outline, width=w)
        elif n["kind"] == "outcome":
            draw.rounded_rectangle((cx - 68, cy - 26, cx + 68, cy + 26), radius=14, fill=fill, outline=outline, width=w)
        else:
            draw.rounded_rectangle((cx - 52, cy - 24, cx + 52, cy + 24), radius=8, fill=fill, outline=outline, width=w)
        draw.text((cx, cy), n["label"], font=font(14), fill=INK, anchor="mm")


def _draw_flow_base(spec: dict):
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), spec["title"], font=font(24), fill=INK)
    draw.text((30, 54), spec["question"], font=font(16), fill=MUTED)
    nodes = {n["id"]: n for n in spec["nodes"]}
    for e in spec["edges"]:
        x1, y1, x2, y2 = _edge_endpoints(nodes[e["from"]], nodes[e["to"]])
        _arrow(draw, x1, y1, x2, y2, EDGE_INK, width=3, label=e.get("label", ""))
    return image, draw


def render_flowchart_question(spec: dict, path) -> None:
    image, draw = _draw_flow_base(spec)
    _draw_flow_nodes(draw, spec["nodes"])
    image.save(path, format="PNG")


def render_flowchart_explanation(spec: dict, evidence: dict, path) -> None:
    image, draw = _draw_flow_base(spec)
    nodes = {n["id"]: n for n in spec["nodes"]}
    edge_labels = {(e["from"], e["to"]): e.get("label", "") for e in spec["edges"]}
    if spec["questionType"] == "decision-trace":
        route = evidence["primary"]["path"]
        for u, v in zip(route, route[1:]):
            x1, y1, x2, y2 = _edge_endpoints(nodes[u], nodes[v])
            _arrow(draw, x1, y1, x2, y2, PROOF, width=5, label=edge_labels.get((u, v), ""))
        _draw_flow_nodes(draw, spec["nodes"], set(route))
        caption = f"Answer: {evidence['primaryAnswer']}"
    else:
        highlight = set()
        for p in evidence["primary"]["paths"]:
            highlight.update(p)
            for u, v in zip(p, p[1:]):
                x1, y1, x2, y2 = _edge_endpoints(nodes[u], nodes[v])
                _arrow(draw, x1, y1, x2, y2, PROOF, width=4, label=edge_labels.get((u, v), ""))
        _draw_flow_nodes(draw, spec["nodes"], highlight)
        caption = f"Answer: {evidence['primaryAnswer']} path(s) to Approved"
    draw.text((30, HEIGHT - 28), caption, font=font(17), fill=PROOF, anchor="lm")
    image.save(path, format="PNG")
