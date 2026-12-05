"""Generate, verify, and render network reasoning tasks."""
from collections import deque
import hashlib
import heapq
import json
from itertools import combinations
from math import hypot
import random

import networkx as nx
from PIL import Image, ImageColor, ImageDraw, ImageFont

GENERATOR_VERSIONS = {
    "reachability": "reachability-grid-v1",
    "failover-route": "failover-grid-v2",
    "disconnecting-link": "cutedge-grid-v2",
    "shortest-route": "shortest-grid-v1",
    "minimum-cut": "directed-cut-grid-v1",
}

NETWORK_QUESTIONS = {
    "reachability": "Can Computer A reach Server B using only active connections?",
    "failover-route": "After the marked failed connection goes down, is another active route available from Computer A to Server B?",
    "disconnecting-link": "Which single active connection failure disconnects Server B from Computer A?",
    "shortest-route": "What is the minimum total latency (ms) from Computer A to Server B along active connections?",
    "minimum-cut": "What is the fewest number of active links that must fail to stop Computer A reaching Server B?",
}

NETWORK_ASSUMPTIONS = {
    "reachability": (
        "Simplified undirected network: active connections allow travel in both directions. "
        "Dashed inactive connections cannot be used. All devices forward traffic equally; "
        "ignore routing rules, permissions, capacity, and latency. Only drawn connections exist."
    ),
    "failover-route": (
        "Simplified undirected network: active solid connections carry traffic in both directions. "
        "The orange link marks the new failure. All dashed connections are unusable. "
        "Determine if an alternate active path still connects Computer A to Server B."
    ),
    "disconnecting-link": (
        "Simplified undirected network: all solid connections are currently active and bidirectional. "
        "Find the single active link whose failure isolates Computer A from Server B."
    ),
    "shortest-route": (
        "Simplified undirected weighted network: each active link shows its latency in milliseconds (ms). "
        "Dashed links cannot be used. Sum link latencies along active connections to find the unique minimum-latency route."
    ),
    "minimum-cut": (
        "Follow active solid links only in the direction of their arrows. "
        "Each link counts as one failure. Dashed links are already inactive."
    ),
}

INK = "#334155"
INACTIVE = "#9b5050"
MARKED_FAILURE = "#a14b05"
PROOF = "#16824a"
ACCENT = "#2c5d8f"
NODE_W, NODE_H = 160, 58


def font(size=20):
    return ImageFont.load_default(size=size)


def _grid_dims(difficulty: str) -> tuple[int, int]:
    return {"easy": (2, 3), "medium": (3, 3), "hard": (3, 4)}[difficulty]


def _build_nodes(rows: int, cols: int, source: str, target: str) -> list[dict]:
    nodes = []
    for row in range(rows):
        for col in range(cols):
            nid = f"n{row * cols + col}"
            label = (
                "Computer A"
                if nid == source
                else "Server B"
                if nid == target
                else f"Router {row * cols + col + 1}"
            )
            role = (
                "workstation"
                if nid == source
                else "server"
                if nid == target
                else "router"
            )
            nodes.append(
                dict(
                    id=nid,
                    label=label,
                    role=role,
                    x=140 + col * 250,
                    y=190 + row * 170,
                )
            )
    return nodes


def _monotone_backbone(rng: random.Random, rows: int, cols: int, source_row: int, target_row: int) -> set[frozenset[int]]:
    route = [(source_row, 0)]
    while route[-1] != (target_row, cols - 1):
        row, col = route[-1]
        moves = []
        if col < cols - 1:
            moves.append((row, col + 1))
        if row != target_row:
            moves.append((row + (1 if target_row > row else -1), col))
        route.append(rng.choice(moves))
    return {
        frozenset((a[0] * cols + a[1], b[0] * cols + b[1]))
        for a, b in zip(route, route[1:])
    }


def _generate_reachability(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GENERATOR_VERSIONS["reachability"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    rows, cols = _grid_dims(difficulty)
    reachable = (index + hashlib.sha256(seed.encode()).digest()[0]) % 2 == 0
    source_row, target_row = rng.randrange(rows), rng.randrange(rows)
    source, target = f"n{source_row * cols}", f"n{target_row * cols + cols - 1}"
    nodes = _build_nodes(rows, cols, source, target)
    backbone = _monotone_backbone(rng, rows, cols, source_row, target_row)
    cut = rng.randrange(cols - 1)
    edges = []
    for row in range(rows):
        for col in range(cols):
            for rr, cc in ((row, col + 1), (row + 1, col)):
                if rr >= rows or cc >= cols:
                    continue
                a, b = row * cols + col, rr * cols + cc
                forced = frozenset((a, b)) in backbone
                if not forced and rng.random() < 0.22:
                    continue
                active = forced or rng.random() < 0.68
                if not reachable and col == cut and cc == cut + 1:
                    active = False
                edges.append(
                    dict(
                        id=f"e{a}-{b}",
                        **{"from": f"n{a}", "to": f"n{b}"},
                        status="active" if active else "failed",
                    )
                )
    return dict(
        family="network-diagrams",
        questionType="reachability",
        width=280 + (cols - 1) * 250,
        height=360 + (rows - 1) * 170,
        nodes=nodes,
        edges=edges,
        source=source,
        target=target,
    )


def _generate_failover(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GENERATOR_VERSIONS["failover-route"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    rows, cols = _grid_dims(difficulty)
    has_alternate = (index + hashlib.sha256(seed.encode()).digest()[0]) % 2 == 0
    source_row, target_row = rng.randrange(rows), rng.randrange(rows)
    source, target = f"n{source_row * cols}", f"n{target_row * cols + cols - 1}"
    nodes = _build_nodes(rows, cols, source, target)

    cut_col = rng.randrange(cols - 1)
    primary_row = rng.randrange(rows)
    failed_pair = frozenset((primary_row * cols + cut_col, primary_row * cols + cut_col + 1))

    # Build a second independent row path when an alternate failover route must exist.
    alt_row = (primary_row + 1) % rows
    edges = []
    for row in range(rows):
        for col in range(cols):
            for rr, cc in ((row, col + 1), (row + 1, col)):
                if rr >= rows or cc >= cols:
                    continue
                a, b = row * cols + col, rr * cols + cc
                pair = frozenset((a, b))
                if pair == failed_pair:
                    edges.append(
                        dict(
                            id=f"e{a}-{b}",
                            **{"from": f"n{a}", "to": f"n{b}"},
                            status="failed",
                            markedFailed=True,
                        )
                    )
                    continue

                if has_alternate:
                    # Keep the alternate horizontal spine and vertical connectors active.
                    forced = (col == cc and (col in (0, cut_col, cut_col + 1, cols - 1))) or (
                        row == rr and row == alt_row
                    )
                    if not forced and rng.random() < 0.25:
                        continue
                    active = forced or rng.random() < 0.65
                else:
                    # Keep the original route intact on both sides of the failed link.
                    if col == cut_col and cc == cut_col + 1:
                        active = False
                    else:
                        active = col == cc or row == primary_row or rng.random() < 0.72
                edges.append(
                    dict(
                        id=f"e{a}-{b}",
                        **{"from": f"n{a}", "to": f"n{b}"},
                        status="active" if active else "failed",
                    )
                )
    return dict(
        family="network-diagrams",
        questionType="failover-route",
        width=280 + (cols - 1) * 250,
        height=360 + (rows - 1) * 170,
        nodes=nodes,
        edges=edges,
        source=source,
        target=target,
        failedEdgeId=f"e{min(failed_pair)}-{max(failed_pair)}",
    )


def _generate_disconnecting_link(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    """Builds a connected network with a single unique bridge separating Computer A and Server B."""
    version = GENERATOR_VERSIONS["disconnecting-link"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    rows, cols = _grid_dims(difficulty)
    source_row, target_row = rng.randrange(rows), rng.randrange(rows)
    source, target = f"n{source_row * cols}", f"n{target_row * cols + cols - 1}"
    nodes = _build_nodes(rows, cols, source, target)

    # A one-column side attaches directly at the endpoint. Wider sides contain cycles.
    cut_choices = {"easy": (0, 1), "medium": (0,), "hard": (0, 1)}
    cut_col = rng.choice(cut_choices[difficulty])
    if cut_col == 0:
        bridge_row = source_row
    elif cut_col == cols - 2:
        bridge_row = target_row
    else:
        bridge_row = rng.randrange(rows)

    bridge_a = bridge_row * cols + cut_col
    bridge_b = bridge_row * cols + cut_col + 1
    bridge_pair = frozenset((bridge_a, bridge_b))

    edges = []
    for row in range(rows):
        for col in range(cols):
            for rr, cc in ((row, col + 1), (row + 1, col)):
                if rr >= rows or cc >= cols:
                    continue
                a, b = row * cols + col, rr * cols + cc
                pair = frozenset((a, b))
                if pair == bridge_pair:
                    edges.append(dict(id=f"e{a}-{b}", **{"from": f"n{a}", "to": f"n{b}"}, status="active"))
                    continue
                if col == cut_col and cc == cut_col + 1:
                    # Drop or mark inactive any parallel edge across the cut column.
                    if rng.random() < 0.45:
                        edges.append(dict(id=f"e{a}-{b}", **{"from": f"n{a}", "to": f"n{b}"}, status="failed"))
                    continue
                single_column_side = col == cc and (
                    (col == 0 and cut_col == 0) or (col == cols - 1 and cut_col == cols - 2)
                )
                if single_column_side and rng.random() >= 0.65:
                    continue
                edges.append(dict(id=f"e{a}-{b}", **{"from": f"n{a}", "to": f"n{b}"},
                                  status="failed" if single_column_side else "active"))

    return dict(
        family="network-diagrams",
        questionType="disconnecting-link",
        width=280 + (cols - 1) * 250,
        height=360 + (rows - 1) * 170,
        nodes=nodes,
        edges=edges,
        source=source,
        target=target,
    )


def _generate_shortest_route(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GENERATOR_VERSIONS["shortest-route"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    rows, cols = _grid_dims(difficulty)
    source_row, target_row = rng.randrange(rows), rng.randrange(rows)
    source, target = f"n{source_row * cols}", f"n{target_row * cols + cols - 1}"
    nodes = _build_nodes(rows, cols, source, target)
    backbone = _monotone_backbone(rng, rows, cols, source_row, target_row)

    edges = []
    for row in range(rows):
        for col in range(cols):
            for rr, cc in ((row, col + 1), (row + 1, col)):
                if rr >= rows or cc >= cols:
                    continue
                a, b = row * cols + col, rr * cols + cc
                forced = frozenset((a, b)) in backbone
                if not forced and rng.random() < 0.2:
                    continue
                active = forced or rng.random() < 0.78
                # Backbone gets slightly lower random weights so non-trivial detours stay natural while avoiding ties.
                weight = rng.randint(2, 7) if forced else rng.randint(5, 16)
                edges.append(
                    dict(
                        id=f"e{a}-{b}",
                        **{"from": f"n{a}", "to": f"n{b}"},
                        status="active" if active else "failed",
                        weight=weight,
                        label=f"{weight} ms" if active else None,
                    )
                )

    # Ensure strictly unique shortest path; nudge a non-backbone edge if tied.
    graph_nx = nx.Graph()
    graph_nx.add_nodes_from(n["id"] for n in nodes)
    for e in edges:
        if e["status"] == "active":
            graph_nx.add_edge(e["from"], e["to"], weight=e["weight"], id=e["id"])

    paths = list(nx.shortest_simple_paths(graph_nx, source, target, weight="weight"))
    if len(paths) >= 2:
        cost0 = sum(graph_nx[u][v]["weight"] for u, v in zip(paths[0], paths[0][1:]))
        cost1 = sum(graph_nx[u][v]["weight"] for u, v in zip(paths[1], paths[1][1:]))
        if cost0 >= cost1 - 1:
            best_edges = {graph_nx[u][v]["id"] for u, v in zip(paths[0], paths[0][1:])}
            for u, v in zip(paths[1], paths[1][1:]):
                eid = graph_nx[u][v]["id"]
                if eid not in best_edges:
                    for edge in edges:
                        if edge["id"] == eid:
                            edge["weight"] += (cost0 - cost1) + 3
                            edge["label"] = f"{edge['weight']} ms"
                    break

    return dict(
        family="network-diagrams",
        questionType="shortest-route",
        width=280 + (cols - 1) * 250,
        height=360 + (rows - 1) * 170,
        nodes=nodes,
        edges=edges,
        source=source,
        target=target,
    )


def _generate_minimum_cut(seed: str, difficulty: str, index: int, attempt: int) -> dict:
    version = GENERATOR_VERSIONS["minimum-cut"]
    digest = hashlib.sha256(f"{version}|{seed}|{difficulty}|{index}|{attempt}".encode()).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    rows, cols = _grid_dims(difficulty)
    source_row, target_row = rng.randrange(rows), rng.randrange(rows)
    second_row = None
    if index % 3 == hashlib.sha256(seed.encode()).digest()[0] % 3 and attempt < 80:
        second_row = rng.choice([row for row in (source_row - 1, source_row + 1) if 0 <= row < rows])
        target_row = rng.choice((source_row, second_row))
    source, target = f"n{source_row * cols}", f"n{target_row * cols + cols - 1}"
    backbone = {}
    if second_row is None:
        for pair in _monotone_backbone(rng, rows, cols, source_row, target_row):
            a, b = sorted(pair)
            backbone[pair] = b - a == cols and target_row < source_row
    else:
        for row in (source_row, second_row):
            for col in range(cols - 1):
                a = row * cols + col
                backbone[frozenset((a, a + 1))] = False
        top, bottom = sorted((source_row, second_row))
        for col, reverse in ((0, source_row == bottom), (cols - 1, target_row == top)):
            backbone[frozenset((top * cols + col, bottom * cols + col))] = reverse
    edges = []
    for row in range(rows):
        for col in range(cols):
            for rr, cc in ((row, col + 1), (row + 1, col)):
                if rr >= rows or cc >= cols:
                    continue
                a, b = row * cols + col, rr * cols + cc
                pair = frozenset((a, b))
                forced = pair in backbone
                if not forced and rng.random() < 0.10:
                    continue
                if forced:
                    reverse = backbone[pair]
                elif col == cc:
                    reverse = rng.random() < 0.5
                else:
                    reverse = rng.random() < 0.20
                active = forced or rng.random() < 0.82
                start, end = (b, a) if reverse else (a, b)
                edges.append({"id": f"e{a}-{b}", "from": f"n{start}", "to": f"n{end}",
                              "status": "active" if active else "failed"})
    return dict(
        family="network-diagrams", questionType="minimum-cut", directed=True,
        width=280 + (cols - 1) * 250, height=360 + (rows - 1) * 170,
        nodes=_build_nodes(rows, cols, source, target), edges=edges, source=source, target=target,
    )


def generate_network_graph(seed: str, difficulty: str, question_type: str, index: int, attempt: int = 0) -> dict:
    if question_type == "reachability":
        return _generate_reachability(seed, difficulty, index, attempt)
    if question_type == "failover-route":
        return _generate_failover(seed, difficulty, index, attempt)
    if question_type == "disconnecting-link":
        return _generate_disconnecting_link(seed, difficulty, index, attempt)
    if question_type == "shortest-route":
        return _generate_shortest_route(seed, difficulty, index, attempt)
    if question_type == "minimum-cut":
        return _generate_minimum_cut(seed, difficulty, index, attempt)
    raise ValueError(f"Unsupported network question type: {question_type}")


def generate_network_batch(seed: str, difficulty: str, question_type: str, count: int) -> list[dict]:
    result, seen = [], set()
    for index in range(count):
        for attempt in range(120):
            graph = generate_network_graph(seed, difficulty, question_type, index, attempt)
            signature = json.dumps(graph, sort_keys=True)
            if signature not in seen:
                # For disconnecting-link, ensure candidate actually has a single unique bridge before accepting.
                if question_type == "disconnecting-link":
                    try:
                        verify_network_dict(graph)
                    except ValueError:
                        continue
                if question_type == "shortest-route":
                    try:
                        verify_network_dict(graph)
                    except ValueError:
                        continue
                seen.add(signature)
                result.append(graph)
                break
        else:
            raise ValueError("Could not generate a distinct valid topology within the retry limit.")
    return result


def _networkx_graph(graph, *, include_failed=False, undirected=False):
    network = nx.DiGraph() if graph.get("directed") and not undirected else nx.Graph()
    network.add_nodes_from(n["id"] for n in graph["nodes"])
    for edge in graph["edges"]:
        if edge["status"] == "active" or include_failed:
            network.add_edge(
                edge["from"],
                edge["to"],
                weight=edge.get("weight", 1),
                id=edge.get("id", f"{edge['from']}-{edge['to']}"),
            )

    return network


def networkx_reference(graph: dict) -> dict:
    qtype = graph.get("questionType", "reachability")
    network = _networkx_graph(graph)
    source, target = graph["source"], graph["target"]
    if qtype == "minimum-cut":
        cut = nx.minimum_edge_cut(network, source, target)
        return {
            "cutSize": len(cut),
            "cutEdgeIds": sorted(network[u][v]["id"] for u, v in cut),
            "answerText": str(len(cut)),
        }
    if qtype in ("reachability", "failover-route"):
        answer = nx.has_path(network, source, target)
        return {
            "reachable": answer,
            "path": nx.shortest_path(network, source, target) if answer else [],
            "answerText": "Yes" if answer else "No",
        }
    if qtype == "disconnecting-link":
        if not nx.has_path(network, source, target):
            return {"criticalEdgeIds": [], "answerText": ""}
        critical = []
        for edge in graph["edges"]:
            if edge["status"] != "active":
                continue
            reduced = network.copy()
            reduced.remove_edge(edge["from"], edge["to"])
            if not nx.has_path(reduced, source, target):
                critical.append(edge["id"])
        labels = {n["id"]: n["label"] for n in graph["nodes"]}
        answer_text = ""
        if len(critical) == 1:
            e = next(item for item in graph["edges"] if item["id"] == critical[0])
            answer_text = f"{labels[e['from']]} – {labels[e['to']]}"
        return {"criticalEdgeIds": sorted(critical), "answerText": answer_text}
    if qtype == "shortest-route":
        if not nx.has_path(network, source, target):
            return {"latencyMs": None, "path": [], "unique": False, "answerText": ""}
        simple_paths = list(nx.shortest_simple_paths(network, source, target, weight="weight"))
        best_path = simple_paths[0]
        best_cost = sum(network[u][v]["weight"] for u, v in zip(best_path, best_path[1:]))
        unique = True
        if len(simple_paths) >= 2:
            second_cost = sum(network[u][v]["weight"] for u, v in zip(simple_paths[1], simple_paths[1][1:]))
            unique = best_cost < second_cost
        labels = {n["id"]: n["label"] for n in graph["nodes"]}
        route_text = " → ".join(labels[n] for n in best_path)
        return {
            "latencyMs": best_cost,
            "path": best_path,
            "unique": unique,
            "answerText": f"{best_cost} ms ({route_text})",
        }
    raise ValueError(f"Unsupported questionType: {qtype}")


def independent_bfs(saved_graph: dict) -> dict:
    """Pure-Python independent checker (BFS / edge-removal BFS / Dijkstra) without NetworkX."""
    qtype = saved_graph.get("questionType", "reachability")
    source, target = saved_graph["source"], saved_graph["target"]

    def run_bfs(skip_edge_ids=()) -> tuple[bool, list[str]]:
        adjacency = {n["id"]: [] for n in saved_graph["nodes"]}
        for edge in saved_graph["edges"]:
            if edge["status"] == "active" and edge.get("id") not in skip_edge_ids:
                adjacency[edge["from"]].append(edge["to"])
                if not saved_graph.get("directed"):
                    adjacency[edge["to"]].append(edge["from"])
        queue = deque([source])
        visited = {source}
        while queue:
            node = queue.popleft()
            for neighbor in adjacency[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return target in visited, sorted(visited)

    if qtype in ("reachability", "failover-route"):
        reachable, visited = run_bfs()
        return {"reachable": reachable, "visited": visited, "answerText": "Yes" if reachable else "No"}

    if qtype == "minimum-cut":
        active_ids = sorted(e["id"] for e in saved_graph["edges"] if e["status"] == "active")
        upper_bound = sum(e["status"] == "active" and e["from"] == source for e in saved_graph["edges"])
        for size in range(upper_bound + 1):
            for cut in combinations(active_ids, size):
                if not run_bfs(cut)[0]:
                    return {"cutSize": size, "cutEdgeIds": list(cut), "answerText": str(size)}
        raise ValueError("No directed cut found")

    if qtype == "disconnecting-link":
        initially_reachable, _ = run_bfs()
        if not initially_reachable:
            return {"criticalEdgeIds": [], "answerText": ""}
        critical = []
        for edge in saved_graph["edges"]:
            if edge["status"] == "active":
                still_ok, _ = run_bfs((edge["id"],))
                if not still_ok:
                    critical.append(edge["id"])
        labels = {n["id"]: n["label"] for n in saved_graph["nodes"]}
        answer_text = ""
        if len(critical) == 1:
            e = next(item for item in saved_graph["edges"] if item["id"] == critical[0])
            answer_text = f"{labels[e['from']]} – {labels[e['to']]}"
        return {"criticalEdgeIds": sorted(critical), "answerText": answer_text}

    if qtype == "shortest-route":
        adjacency = {n["id"]: [] for n in saved_graph["nodes"]}
        for edge in saved_graph["edges"]:
            if edge["status"] == "active":
                w = edge.get("weight", 1)
                adjacency[edge["from"]].append((edge["to"], w))
                adjacency[edge["to"]].append((edge["from"], w))

        # Track best AND second-best simple path costs via Dijkstra-style K=2 path search.
        pq = [(0, [source])]
        found_paths = []
        while pq and len(found_paths) < 2:
            cost, path = heapq.heappop(pq)
            curr = path[-1]
            if curr == target:
                found_paths.append((cost, path))
                continue
            for nxt, w in adjacency[curr]:
                if nxt not in path:
                    heapq.heappush(pq, (cost + w, path + [nxt]))
        if not found_paths:
            return {"latencyMs": None, "path": [], "unique": False, "answerText": ""}
        best_cost, best_path = found_paths[0]
        unique = len(found_paths) == 1 or best_cost < found_paths[1][0]
        labels = {n["id"]: n["label"] for n in saved_graph["nodes"]}
        route_text = " → ".join(labels[n] for n in best_path)
        return {
            "latencyMs": best_cost,
            "path": best_path,
            "unique": unique,
            "answerText": f"{best_cost} ms ({route_text})",
        }
    raise ValueError(f"Unsupported questionType: {qtype}")


def network_answers_agree(qtype, reference, checker):
    if qtype in ("reachability", "failover-route"):
        return reference["reachable"] == checker["reachable"]
    if qtype == "disconnecting-link":
        return (
            len(reference["criticalEdgeIds"]) == 1
            and reference["criticalEdgeIds"] == checker["criticalEdgeIds"]
        )
    if qtype == "shortest-route":
        return (
            reference["unique"]
            and checker["unique"]
            and reference["latencyMs"] is not None
            and reference["latencyMs"] == checker["latencyMs"]
            and reference["path"] == checker["path"]
        )
    if qtype == "minimum-cut":
        return reference["cutSize"] == checker["cutSize"] and reference["cutSize"] > 0
    return False


def misconception_answers(graph):
    kind = graph.get("questionType", "reachability")
    source, target = graph["source"], graph["target"]
    candidates = []
    if kind in ("reachability", "failover-route", "minimum-cut"):
        active = _networkx_graph(graph)
        all_links = _networkx_graph(graph, include_failed=True)
        if kind == "minimum-cut":
            correct = nx.edge_connectivity(active, source, target)
            undirected = _networkx_graph(graph, undirected=True)
            candidates.extend((
                ("Treating arrows as bidirectional", nx.edge_connectivity(undirected, source, target)),
                ("Counting inactive links as usable", nx.edge_connectivity(all_links, source, target)),
            ))
        else:
            correct = "Yes" if nx.has_path(active, source, target) else "No"
            candidates.append(("Counting inactive links as usable", "Yes" if nx.has_path(all_links, source, target) else "No"))
    elif kind == "shortest-route":
        active = _networkx_graph(graph)
        correct = nx.shortest_path_length(active, source, target, weight="weight")
        hop_path = nx.shortest_path(active, source, target)
        candidates.append(("Choosing a route by hop count instead of latency", nx.path_weight(active, hop_path, weight="weight")))
    else:
        return []
    return [{"label": label, "answer": str(answer)} for label, answer in candidates if answer != correct]


def verify_network_dict(graph: dict, raw_bytes: bytes | None = None) -> dict:
    qtype = graph.get("questionType", "reachability")
    reference = networkx_reference(graph)
    checker = independent_bfs(graph)
    agreed = network_answers_agree(qtype, reference, checker)

    sha = hashlib.sha256(raw_bytes if raw_bytes is not None else json.dumps(graph, sort_keys=True).encode()).hexdigest()
    evidence = {
        "networkx": reference,
        "bfs": checker,
        "agreed": agreed,
        "primaryLabel": "NetworkX solver",
        "primaryAnswer": reference["answerText"],
        "independentLabel": "Independent BFS / Dijkstra checker",
        "independentAnswer": checker["answerText"],
        "graphSha256": sha,
        "specSha256": sha,
        "checkerVersion": f"network-{qtype}-v1",
    }
    if not agreed:
        raise ValueError("NetworkX and independent checker disagree or problem is non-unique.")
    return evidence


def check_network_layout(graph: dict) -> dict:
    errors = []
    nodes = {n["id"]: n for n in graph["nodes"]}
    if len(nodes) != len(graph["nodes"]) or not 1 <= len(nodes) <= 12:
        errors.append("Node IDs must be unique; supported node count is 1–12.")
    if graph.get("source") not in nodes or graph.get("target") not in nodes:
        errors.append("Source and target must exist.")
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for n in nodes.values():
        if not (100 <= n["x"] <= graph["width"] - 100 and 155 <= n["y"] <= graph["height"] - 120):
            errors.append("Node or label outside diagram area.")
        if draw.textlength(n["label"], font=font()) > NODE_W - 16:
            errors.append("Label exceeds node box.")
    for a, b in combinations(nodes.values(), 2):
        if abs(a["x"] - b["x"]) < NODE_W + 30 and abs(a["y"] - b["y"]) < NODE_H + 30:
            errors.append("Node boxes overlap or have insufficient clearance.")
    segments, seen = [], set()
    for edge in graph["edges"]:
        a, b = nodes.get(edge["from"]), nodes.get(edge["to"])
        pair = frozenset((edge["from"], edge["to"]))
        if not a or not b or a == b or pair in seen or edge["status"] not in ("active", "failed"):
            errors.append("Invalid or duplicate edge.")
            continue
        seen.add(pair)
        dx, dy = abs(a["x"] - b["x"]), abs(a["y"] - b["y"])
        if (dx, dy) not in ((250, 0), (0, 170)):
            errors.append("Only adjacent orthogonal grid edges are supported.")
        if edge.get("label") and draw.textlength(edge["label"], font=font(16)) > 72:
            errors.append("Edge latency label exceeds gap clearance.")
        for n in nodes.values():
            if n["id"] in pair:
                continue
            if (
                dx == 0
                and abs(n["x"] - a["x"]) <= NODE_W / 2 + 10
                and min(a["y"], b["y"]) - NODE_H / 2 <= n["y"] <= max(a["y"], b["y"]) + NODE_H / 2
            ) or (
                dy == 0
                and abs(n["y"] - a["y"]) <= NODE_H / 2 + 10
                and min(a["x"], b["x"]) - NODE_W / 2 <= n["x"] <= max(a["x"], b["x"]) + NODE_W / 2
            ):
                errors.append("Edge obscures unrelated node or label.")
        segments.append((a, b, pair))
    for (a, b, ids1), (c, d, ids2) in combinations(segments, 2):
        if ids1 & ids2:
            continue
        if (
            max(min(a["x"], b["x"]), min(c["x"], d["x"])) <= min(max(a["x"], b["x"]), max(c["x"], d["x"]))
            and max(min(a["y"], b["y"]), min(c["y"], d["y"])) <= min(max(a["y"], b["y"]), max(c["y"], d["y"]))
        ):
            errors.append("Unconnected edges cross or overlap.")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "checkerVersion": "orthogonal-layout-v1",
        "constraints": [
            "adjacent orthogonal edges",
            "no crossings",
            "node and label clearance",
            "labels fit boxes",
            "diagram bounds",
        ],
        "nodeCount": len(nodes),
        "edgeCount": len(graph["edges"]),
    }


def _line(draw, start, end, color, dashed=False, width=4):
    if not dashed:
        draw.line((start, end), fill=color, width=width)
        return
    distance = hypot(end[0] - start[0], end[1] - start[1])
    for step in range(0, int(distance), 17):
        t, u = step / distance, min(step + 10, distance) / distance
        draw.line(
            (
                (start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t),
                (start[0] + (end[0] - start[0]) * u, start[1] + (end[1] - start[1]) * u),
            ),
            fill=color,
            width=width,
        )


def _arrow(draw, start, end, color):
    dx, dy = end[0] - start[0], end[1] - start[1]
    distance = hypot(dx, dy)
    ux, uy = dx / distance, dy / distance
    x, y = start[0] + 0.64 * dx, start[1] + 0.64 * dy
    base_x, base_y = x - 13 * ux, y - 13 * uy
    draw.polygon(((x, y), (base_x - 8 * uy, base_y + 8 * ux),
                  (base_x + 8 * uy, base_y - 8 * ux)), fill=color)


def _base_network(graph):
    qtype = graph.get("questionType", "reachability")
    image = Image.new("RGB", (graph["width"], graph["height"]), "white")
    draw = ImageDraw.Draw(image)
    titles = {
        "reachability": ("Can Computer A reach Server B", "using only active connections?", "Undirected network. Active links work both ways."),
        "failover-route": ("After the marked connection goes down,", "can Computer A still reach Server B?", "Undirected network. All dashed links are down."),
        "disconnecting-link": ("Which single connection failure", "isolates Server B from Computer A?", "All solid links are active and bidirectional."),
        "shortest-route": ("What is the minimum latency (ms)", "from Computer A to Server B?", "Sum ms weights along active solid connections."),
        "minimum-cut": ("What is the fewest number of active links", "that must fail to block Computer A from Server B?", "Follow solid links only in the direction of their arrows."),
    }
    t1, t2, sub = titles.get(qtype, titles["reachability"])
    draw.text((35, 25), t1, font=font(25), fill=INK)
    draw.text((35, 58), t2, font=font(25), fill=INK)
    draw.text((35, 101), sub, font=font(18), fill=INK)

    nodes = {n["id"]: n for n in graph["nodes"]}
    for e in graph["edges"]:
        a, b = nodes[e["from"]], nodes[e["to"]]
        failed = e["status"] == "failed"
        marked = failed and e.get("markedFailed")
        color = MARKED_FAILURE if marked else INACTIVE if failed else INK
        start, end = (a["x"], a["y"]), (b["x"], b["y"])
        _line(draw, start, end, color, failed)
        if graph.get("directed"):
            _arrow(draw, start, end, color)
        if failed:
            mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
            if marked:
                draw.rounded_rectangle((mx - 15, my - 15, mx + 15, my + 15), radius=4, fill="white", outline=color, width=3)
            else:
                draw.ellipse((mx - 12, my - 12, mx + 12, my + 12), fill="white", outline=color, width=2)
            draw.line((mx - 5, my - 5, mx + 5, my + 5), fill=color, width=2)
            draw.line((mx + 5, my - 5, mx - 5, my + 5), fill=color, width=2)
        elif e.get("label"):
            mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
            draw.rounded_rectangle((mx - 30, my - 13, mx + 30, my + 13), radius=5, fill="white", outline="#cbd5e1", width=2)
            draw.text((mx, my), e["label"], font=font(15), fill=INK, anchor="mm")

    y = graph["height"] - 65
    _line(draw, (35, y), (90, y), INK)
    draw.text((102, y - 12), "Active", fill=INK, font=font())
    if any(e["status"] != "active" for e in graph["edges"]):
        _line(draw, (235, y), (290, y), INACTIVE, True)
        draw.text((302, y - 12), "Inactive (unusable)", fill=INK, font=font())
    if any(e["status"] == "failed" and e.get("markedFailed") for e in graph["edges"]):
        draw.rounded_rectangle((535, y - 11, 557, y + 11), radius=3, outline=MARKED_FAILURE, width=3)
        draw.text((569, y - 12), "New failure", fill=INK, font=font())
    return image, draw


def _draw_nodes(draw, graph, visited=None):
    for n in graph["nodes"]:
        x, y = n["x"], n["y"]
        marked = visited is not None and n["id"] in visited
        draw.rounded_rectangle(
            (x - NODE_W / 2, y - NODE_H / 2, x + NODE_W / 2, y + NODE_H / 2),
            radius=9,
            fill="#e2f4e8" if marked else "#f1f5f9",
            outline=PROOF if marked else INK,
            width=3,
        )
        draw.text((x, y), n["label"], font=font(), fill=INK, anchor="mm")


def render_network_question(graph: dict, path) -> None:
    clean = {
        key: graph[key]
        for key in ("width", "height", "nodes", "edges", "questionType", "directed")
        if key in graph
    }
    image, draw = _base_network(clean)
    _draw_nodes(draw, clean)
    image.save(path, format="PNG")


def check_network_question_png(graph, path):
    """Verify that the saved question actually contains the expected diagram marks."""
    ink = ImageColor.getrgb(INK)
    proof = ImageColor.getrgb(PROOF)
    nodes = {node["id"]: node for node in graph["nodes"]}
    errors = []
    with Image.open(path) as saved:
        if saved.format != "PNG" or saved.size != (graph["width"], graph["height"]):
            return ["Question PNG dimensions or format differ from the graph."]
        pixels = saved.convert("RGB")
        for node in nodes.values():
            x, y = node["x"], node["y"]
            label = pixels.crop((x - 70, y - 15, x + 70, y + 16))
            if ink not in label.getdata():
                errors.append(f"Missing rendered label for {node['label']}.")
        for edge in graph["edges"]:
            a, b = nodes[edge["from"]], nodes[edge["to"]]
            if edge["status"] == "active":
                # Sample the stroke before any midpoint latency badge.
                color, fraction = ink, 0.37
            else:
                color = ImageColor.getrgb(MARKED_FAILURE if edge.get("markedFailed") else INACTIVE)
                fraction = 0.5
            x = round(a["x"] + fraction * (b["x"] - a["x"]))
            y = round(a["y"] + fraction * (b["y"] - a["y"]))
            if pixels.getpixel((x, y)) != color:
                errors.append(f"Missing rendered link {edge['id']}.")
            if graph.get("directed"):
                dx, dy = b["x"] - a["x"], b["y"] - a["y"]
                distance = hypot(dx, dy)
                arrow_x = round(a["x"] + 0.64 * dx - (10 * dx + 4 * dy) / distance)
                arrow_y = round(a["y"] + 0.64 * dy - (10 * dy - 4 * dx) / distance)
                if pixels.getpixel((arrow_x, arrow_y)) != color:
                    errors.append(f"Missing rendered arrow on {edge['id']}.")
        if proof in pixels.getdata():
            errors.append("Question PNG contains answer-overlay pixels.")
    return errors


def render_network_explanation(graph: dict, evidence: dict, path) -> None:
    qtype = graph.get("questionType", "reachability")
    image, draw = _base_network(graph)
    nodes = {n["id"]: n for n in graph["nodes"]}

    if qtype in ("reachability", "failover-route"):
        route = evidence["networkx"]["path"]
        for a, b in zip(route, route[1:]):
            _line(draw, (nodes[a]["x"], nodes[a]["y"]), (nodes[b]["x"], nodes[b]["y"]), PROOF, width=8)
        _draw_nodes(draw, graph, set(evidence["bfs"]["visited"]))
        caption = (
            "YES: green path reaches Server B."
            if route
            else "NO: green nodes reachable; Server B is outside."
        )
    elif qtype == "disconnecting-link":
        critical_ids = set(evidence["networkx"]["criticalEdgeIds"])
        for e in graph["edges"]:
            if e["id"] in critical_ids:
                a, b = nodes[e["from"]], nodes[e["to"]]
                _line(draw, (a["x"], a["y"]), (b["x"], b["y"]), PROOF, width=9)
        _draw_nodes(draw, graph, set())
        caption = f"Cut link: {evidence['networkx']['answerText']}"
    elif qtype == "shortest-route":
        route = evidence["networkx"]["path"]
        for a, b in zip(route, route[1:]):
            _line(draw, (nodes[a]["x"], nodes[a]["y"]), (nodes[b]["x"], nodes[b]["y"]), PROOF, width=8)
        for e in graph["edges"]:
            if e.get("label"):
                a, b = nodes[e["from"]], nodes[e["to"]]
                mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
                draw.rounded_rectangle((mx - 30, my - 13, mx + 30, my + 13), radius=5, fill="white", outline=PROOF if any({e["from"], e["to"]} == {u, v} for u, v in zip(route, route[1:])) else "#cbd5e1", width=2)
                draw.text((mx, my), e["label"], font=font(15), fill=INK, anchor="mm")
        _draw_nodes(draw, graph, set(route))
        caption = f"Minimum latency: {evidence['networkx']['latencyMs']} ms"
    elif qtype == "minimum-cut":
        cut_ids = set(evidence["networkx"]["cutEdgeIds"])
        for edge in graph["edges"]:
            if edge["id"] in cut_ids:
                a, b = nodes[edge["from"]], nodes[edge["to"]]
                start, end = (a["x"], a["y"]), (b["x"], b["y"])
                _line(draw, start, end, PROOF, width=8)
                _arrow(draw, start, end, PROOF)
        _draw_nodes(draw, graph)
        caption = f"Minimum links to cut: {len(cut_ids)}. Green links show one solution."
    else:
        _draw_nodes(draw, graph)
        caption = ""

    draw.text((35, graph["height"] - 30), caption, font=font(18), fill=PROOF)
    image.save(path, format="PNG")
