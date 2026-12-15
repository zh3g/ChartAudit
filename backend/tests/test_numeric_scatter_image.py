import io
import cv2
import numpy as np
from backend.general_chart_reader import read_numeric_scatter


def test_numeric_scatter_calibrates_ticks_and_excludes_legend(monkeypatch):
    from backend import scatter_coverage, chart_upload
    image = np.full((300, 400, 3), 255, np.uint8)
    for point in [(100, 80), (200, 130), (300, 180)]:
        cv2.circle(image, point, 5, (0, 0, 255), -1)
    cv2.circle(image, (270, 220), 4, (255, 0, 0), -1)
    ok, encoded = cv2.imencode('.png', image)
    assert ok
    monkeypatch.setattr(scatter_coverage, '_model_json', lambda *a, **kw: {
        'scale': 'linear', 'plot_box': [.2, .2, .8, .8],
        'x_ticks': [{'ratio': .25, 'value': 0}, {'ratio': .75, 'value': 10}],
        'y_ticks': [{'ratio': .25, 'value': 10}, {'ratio': .7, 'value': 0}],
    })
    boxes = []
    def label(text, cx, cy, x0=None):
        return {'text': text, 'cx': cx, 'cy': cy, 'x0': x0 if x0 is not None else cx-4,
                'x1': cx+4, 'y0': cy-4, 'y1': cy+4}
    boxes.extend([label(str(v), p, 250) for p,v in [(100,0),(200,5),(300,10)]])
    boxes.extend([label(str(v), 60, p) for p,v in [(80,10),(130,5),(180,0)]])
    boxes.append(label('legend', 305, 220, 280))
    monkeypatch.setattr(chart_upload, '_ocr_boxes', lambda image: boxes)
    result = read_numeric_scatter(encoded.tobytes())
    assert len(result['points']) == 3
    assert [(round(float(p['category'])), round(p['value'])) for p in result['points']] == [(0,10),(5,5),(10,0)]
    assert all(p['status'] == 'review' for p in result['points'])
