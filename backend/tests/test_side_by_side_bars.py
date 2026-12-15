"""Adjacent axes with compressed model x coordinates and error caps."""
from copy import deepcopy
import numpy as np
import pytest

from backend.side_by_side_bars import reconcile_plots


@pytest.mark.parametrize("problem", ["none", "missing", "overlap", "printed", "duplicate", "log"])
def test_bar_centers_and_tops(problem):
    image = np.full((140, 300, 3), 255, np.uint8)
    frames = {}
    for key, left in (("a", 10), ("b", 160)):
        frames[key] = dict(ok=True, x_spine=left, x_plot_span=(left, left+125),
                           y_top_spine=10, y_baseline_top=110)
        for offset, top in [(10, 34), (50, 29), (90, 70)]:
            x = left + offset
            image[top:110, x:x+21] = 162
            image[top-10:top+5, x+10] = 0
            image[top-4, x+3:x+18] = 0
    obs = dict(chart_type="bar", cv_refinement={"axes": frames},
               y_axes={key: dict(scale="linear", baseline_value=0) for key in frames},
               points=[dict(axis_id="a", position_x_ratio=x, value_source="axis_position")
                       for x in (.12, .19, .26, .33, .40, .47)])
    if problem == "missing":
        image[:, 250:275] = 255
    elif problem == "overlap":
        frames["b"]["x_plot_span"] = (120, 285)
    elif problem == "printed":
        obs["points"][0]["value_source"] = "printed"
    elif problem == "duplicate":
        obs["points"][1]["position_x_ratio"] = .12
    elif problem == "log":
        obs["y_axes"]["b"]["scale"] = "log"
    before = deepcopy(obs)
    reconcile_plots(image, obs)
    if problem != "none":
        assert obs == before
        return
    points = obs["points"]
    assert [p["axis_id"] for p in points] == list("aaabbb")
    assert [p["position_x_ratio"]*300 for p in points] == pytest.approx([30,70,110,180,220,260])
    assert [p["position_y_ratio"]*140 for p in points] == pytest.approx([34,29,70]*2)
