"""PNG renderer and layout-constraint checker across all 7 visual task families."""
from .families import applied_visuals, river_gauges, technical_sheets
from .families.bar_pie import (
    check_bar_pie_layout,
    render_bar_pie_explanation,
    render_bar_pie_question,
)
from .families.charts import (
    check_chart_layout,
    render_chart_explanation,
    render_chart_question,
)
from .families.flowcharts import (
    check_flowchart_layout,
    render_flowchart_explanation,
    render_flowchart_question,
)
from .families.grids import (
    check_grid_layout,
    render_grid_explanation,
    render_grid_question,
)
from .families.networks import (
    check_network_layout,
    render_network_explanation,
    render_network_question,
)
from .families.scenes import (
    check_scene_layout,
    render_scene_explanation,
    render_scene_question,
)
from .families.tables import (
    check_table_layout,
    render_table_explanation,
    render_table_question,
)

LAYOUT_CHECKERS = {
    **dict.fromkeys(applied_visuals.CATALOG, applied_visuals.layout),
    **dict.fromkeys(technical_sheets.CATALOG, technical_sheets.layout),
    "river-gauges": river_gauges.layout,
    "network-diagrams": check_network_layout,
    "financial-charts": check_chart_layout,
    "object-scenes": check_scene_layout,
    "bar-pie-charts": check_bar_pie_layout,
    "table-grids": check_table_layout,
    "flowcharts": check_flowchart_layout,
    "geometry-grids": check_grid_layout,
}

QUESTION_RENDERERS = {
    **dict.fromkeys(applied_visuals.CATALOG, applied_visuals.render),
    **dict.fromkeys(technical_sheets.CATALOG, technical_sheets.render),
    "river-gauges": river_gauges.render,
    "network-diagrams": render_network_question,
    "financial-charts": render_chart_question,
    "object-scenes": render_scene_question,
    "bar-pie-charts": render_bar_pie_question,
    "table-grids": render_table_question,
    "flowcharts": render_flowchart_question,
    "geometry-grids": render_grid_question,
}

EXPLANATION_RENDERERS = {
    **dict.fromkeys(applied_visuals.CATALOG, applied_visuals.proof),
    **dict.fromkeys(technical_sheets.CATALOG, technical_sheets.proof),
    "river-gauges": river_gauges.proof,
    "network-diagrams": render_network_explanation,
    "financial-charts": render_chart_explanation,
    "object-scenes": render_scene_explanation,
    "bar-pie-charts": render_bar_pie_explanation,
    "table-grids": render_table_explanation,
    "flowcharts": render_flowchart_explanation,
    "geometry-grids": render_grid_explanation,
}


def check_layout(spec: dict) -> dict:
    family = spec.get("family", "network-diagrams")
    fn = LAYOUT_CHECKERS.get(family)
    if not fn:
        return {"passed": False, "errors": [f"Unsupported family: {family}"], "checkerVersion": "unknown", "constraints": []}
    return fn(spec)


def render_question(spec: dict, path) -> None:
    family = spec.get("family", "network-diagrams")
    fn = QUESTION_RENDERERS.get(family)
    if not fn:
        raise ValueError(f"Unsupported family: {family}")
    fn(spec, path)


def render_explanation(spec: dict, evidence: dict, path) -> None:
    family = spec.get("family", "network-diagrams")
    fn = EXPLANATION_RENDERERS.get(family)
    if not fn:
        raise ValueError(f"Unsupported family: {family}")
    fn(spec, evidence, path)
