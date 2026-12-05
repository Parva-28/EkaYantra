"""Independent verification dispatcher across all 7 visual task families."""
import hashlib
import json

from .families import applied_visuals, river_gauges, technical_sheets
from .families.bar_pie import verify_bar_pie_dict
from .families.charts import verify_chart_dict
from .families.flowcharts import verify_flowchart_dict
from .families.grids import verify_grid_dict
from .families.networks import (
    independent_bfs as _network_independent_bfs,
    network_answers_agree,
    networkx_reference as _network_networkx_reference,
)
from .families.scenes import verify_scene_dict
from .families.tables import verify_table_dict


class VerificationError(ValueError):
    def __init__(self, evidence):
        super().__init__("Primary and independent verifiers disagree; batch rejected.")
        self.evidence = evidence


def networkx_reference(graph: dict) -> dict:
    return _network_networkx_reference(graph)


def independent_bfs(saved_graph: dict) -> dict:
    return _network_independent_bfs(saved_graph)


def verify_saved_graph(spec_path) -> dict:
    raw = spec_path.read_bytes()
    spec = json.loads(raw)
    family = spec.get("family", "network-diagrams")

    if family == "network-diagrams":
        qtype = spec.get("questionType", "reachability")
        reference = networkx_reference(spec)
        checker = independent_bfs(spec)
        agreed = network_answers_agree(qtype, reference, checker)

        sha = hashlib.sha256(raw).hexdigest()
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
            "checkerVersion": "bfs-v1" if qtype == "reachability" else f"network-{qtype}-v1",
        }
        if not agreed:
            raise VerificationError(evidence)
        return evidence

    verifiers = {
        **dict.fromkeys(technical_sheets.CATALOG, technical_sheets.verify),
        **dict.fromkeys(applied_visuals.CATALOG, applied_visuals.verify),
        "river-gauges": river_gauges.verify,
        "financial-charts": verify_chart_dict,
        "object-scenes": verify_scene_dict,
        "bar-pie-charts": verify_bar_pie_dict,
        "table-grids": verify_table_dict,
        "flowcharts": verify_flowchart_dict,
        "geometry-grids": verify_grid_dict,
    }
    fn = verifiers.get(family)
    if not fn:
        raise VerificationError({"agreed": False, "error": f"Unsupported family: {family}"})
    try:
        return fn(spec, raw)
    except ValueError as error:
        raise VerificationError({"agreed": False, "error": str(error)}) from error
