"""Unified generator dispatcher across all 25 visual task families."""
from .families import applied_visuals, river_gauges, technical_sheets
from .families.bar_pie import (
    BAR_PIE_ASSUMPTIONS,
    BAR_PIE_QUESTIONS,
    BAR_PIE_VERSIONS,
    generate_bar_pie_batch,
)
from .families.charts import (
    CHART_ASSUMPTIONS,
    CHART_GENERATOR_VERSIONS,
    CHART_QUESTIONS,
    generate_chart_batch,
)
from .families.flowcharts import (
    FLOWCHART_ASSUMPTIONS,
    FLOWCHART_VERSIONS,
    generate_flowchart_batch,
)
from .families.grids import (
    GRID_ASSUMPTIONS,
    GRID_VERSIONS,
    generate_grid_batch,
)
from .families.networks import (
    GENERATOR_VERSIONS as NETWORK_GENERATOR_VERSIONS,
    NETWORK_ASSUMPTIONS,
    NETWORK_QUESTIONS,
    generate_network_batch,
    generate_network_graph,
)
from .families.scenes import (
    SCENE_ASSUMPTIONS,
    SCENE_GENERATOR_VERSIONS,
    generate_scene_batch,
)
from .families.tables import (
    TABLE_ASSUMPTIONS,
    TABLE_VERSIONS,
    generate_table_batch,
)

GENERATOR_VERSION = NETWORK_GENERATOR_VERSIONS["reachability"]
QUESTION = NETWORK_QUESTIONS["reachability"]
ASSUMPTIONS = NETWORK_ASSUMPTIONS["reachability"]

FAMILY_QUESTION_TYPES = {
    **{family: (kind,) for family, (_, kind) in technical_sheets.CATALOG.items()},
    **{family: (meta[1],) for family, meta in applied_visuals.CATALOG.items()},
    "river-gauges": ("water-threshold",),
    "network-diagrams": tuple(NETWORK_GENERATOR_VERSIONS.keys()),
    "financial-charts": tuple(CHART_GENERATOR_VERSIONS.keys()),
    "object-scenes": tuple(SCENE_GENERATOR_VERSIONS.keys()),
    "bar-pie-charts": tuple(BAR_PIE_VERSIONS.keys()),
    "table-grids": tuple(TABLE_VERSIONS.keys()),
    "flowcharts": tuple(FLOWCHART_VERSIONS.keys()),
    "geometry-grids": tuple(GRID_VERSIONS.keys()),
}


def get_task_metadata(family: str, question_type: str, spec: dict) -> dict:
    if family in applied_visuals.CATALOG:
        return dict(generatorVersion=applied_visuals.version_for(question_type), question=applied_visuals.CATALOG[family][2], assumptions="Use only the displayed observations.")
    if family in technical_sheets.CATALOG:
        return dict(generatorVersion=spec["version"], question=spec["question"],
                    assumptions="Read the dimensions, labels or quantities on the sheet.")
    if family == "river-gauges":
        return dict(generatorVersion=river_gauges.VERSION, question=river_gauges.QUESTION, assumptions="Equality counts as reaching the threshold.")
    if family == "network-diagrams":
        return {
            "generatorVersion": NETWORK_GENERATOR_VERSIONS[question_type],
            "question": NETWORK_QUESTIONS[question_type],
            "assumptions": NETWORK_ASSUMPTIONS[question_type],
        }
    if family == "financial-charts":
        return {
            "generatorVersion": CHART_GENERATOR_VERSIONS[question_type],
            "question": CHART_QUESTIONS[question_type],
            "assumptions": CHART_ASSUMPTIONS[question_type],
        }
    if family == "object-scenes":
        return {
            "generatorVersion": SCENE_GENERATOR_VERSIONS[question_type],
            "question": spec["question"],
            "assumptions": SCENE_ASSUMPTIONS[question_type],
        }
    if family == "bar-pie-charts":
        return {
            "generatorVersion": BAR_PIE_VERSIONS[question_type],
            "question": BAR_PIE_QUESTIONS[question_type],
            "assumptions": BAR_PIE_ASSUMPTIONS[question_type],
        }
    if family == "table-grids":
        return {
            "generatorVersion": TABLE_VERSIONS[question_type],
            "question": spec["question"],
            "assumptions": TABLE_ASSUMPTIONS[question_type],
        }
    if family == "flowcharts":
        return {
            "generatorVersion": FLOWCHART_VERSIONS[question_type],
            "question": spec["question"],
            "assumptions": FLOWCHART_ASSUMPTIONS[question_type],
        }
    if family == "geometry-grids":
        return {
            "generatorVersion": GRID_VERSIONS[question_type],
            "question": spec["question"],
            "assumptions": GRID_ASSUMPTIONS[question_type],
        }
    raise ValueError(f"Unsupported image family: {family}")


def generate_graph(seed: str, difficulty: str, index: int, attempt: int = 0) -> dict:
    return generate_network_graph(seed, difficulty, "reachability", index, attempt)


def generate_batch(
    seed: str,
    difficulty: str,
    count: int,
    family: str = "network-diagrams",
    question_type: str = "reachability",
) -> list[dict]:
    if question_type not in FAMILY_QUESTION_TYPES.get(family, ()):
        raise ValueError(f"Question type '{question_type}' is not supported for family '{family}'.")
    dispatch = {
        **dict.fromkeys(applied_visuals.CATALOG, applied_visuals.generate),
        "river-gauges": river_gauges.generate,
        "network-diagrams": generate_network_batch,
        "financial-charts": generate_chart_batch,
        "object-scenes": generate_scene_batch,
        "bar-pie-charts": generate_bar_pie_batch,
        "table-grids": generate_table_batch,
        "flowcharts": generate_flowchart_batch,
        "geometry-grids": generate_grid_batch,
    }
    if family in technical_sheets.CATALOG:
        return technical_sheets.generate(family, seed, difficulty, question_type, count)
    return dispatch[family](seed, difficulty, question_type, count)
