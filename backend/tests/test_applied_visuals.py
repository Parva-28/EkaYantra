import json

import pytest
from PIL import ImageChops

from backend.families import applied_visuals as visuals


@pytest.mark.parametrize("family", visuals.CATALOG)
def test_seeded_cases_have_reproducible_clean_images_and_checked_answers(family):
    kind = visuals.CATALOG[family][1]
    specs = visuals.generate("repeatable", "medium", kind, 3)
    repeated = visuals.generate("repeatable", "medium", kind, 3)
    assert specs == repeated
    assert len({s["constructionTarget"] for s in specs}) >= 2
    for spec, regenerated in zip(specs, repeated):
        raw = json.dumps(spec).encode()
        evidence = visuals.verify(spec, raw)
        assert visuals.layout(spec)["passed"]
        clean = visuals.draw_image(spec)
        assert clean.tobytes() == visuals.draw_image(regenerated).tobytes()
        assert ImageChops.difference(clean, visuals.draw_image(spec, evidence)).getbbox()
        with pytest.raises(ValueError, match="disagrees"):
            visuals.verify(dict(spec, constructionTarget="wrong"), raw)


def test_lab_interval_includes_both_boundaries():
    spec, = visuals.generate("limits", "hard", "lab-range", 1)
    for result, expected in [("3.49", "Below"), ("3.50", "Within"), ("5.00", "Within"), ("5.01", "Above")]:
        assert visuals.solve(dict(spec, result=result))[0] == expected
