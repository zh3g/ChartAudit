import io

import cv2
import numpy as np
import pytest
from openpyxl import Workbook

from backend.auto_align import auto_compare
from backend.general_geometry import refine_plot


def test_condition_mean_and_relative_error():
    wb = Workbook()
    for row in [["Figure","Condition","Mean","SD"],["1D","Group +/+",0,5],
                ["1D","Group -/-",0.000001,8],["2D","Other +/+",8,1],["2D","Other -/-",7,1]]:
        wb.active.append(row)
    blob = io.BytesIO()
    wb.save(blob)
    chart = {"points":[{"category":"+/+","value":1},{"category":"-/-","value":0.0000012}]}
    with pytest.raises(ValueError, match="多个图号"):
        auto_compare(blob.getvalue(),"data.xlsx",chart,panel_label="D")
    result = auto_compare(blob.getvalue(),"data.xlsx",chart,panel_label="Fig 1D")
    assert result["matched"] == 2
    assert result["rows"][0]["relative_error"] is None
    assert result["mape_count"] == 1
    assert result["mape"] == pytest.approx(.2)


@pytest.mark.parametrize("kind",["bar","line"])
def test_geometry_uses_image_ticks_and_markers(kind):
    img = np.full((300,300,3),255,np.uint8)
    cv2.line(img,(50,50),(50,250),(0,0,0),2)
    cv2.line(img,(50,250),(280,250),(0,0,0),2)
    ticks = []
    for i in range(5):
        y = 250-50*i
        cv2.line(img,(42,y),(50,y),(0,0,0),2)
        ticks.append(dict(coordinate=y/300,value=str(i)))
    points = []
    for x,y in [(100,100),(200,150)]:
        if kind == "bar":
            cv2.rectangle(img,(x-20,y),(x+20,249),(90,90,90),-1)
        else:
            cv2.circle(img,(x,y),5,(220,0,0),2)
        points.append(dict(category=str(x),position=dict(x=x/300,y=(y+10)/300),value_source="axis_position"))
    if kind == "bar":
        points.append(points[0].copy())
    data = dict(chart_type=kind,numeric_axis=dict(axis="y",scale="linear",ticks=ticks),points=points)
    refine_plot(cv2.imencode(".png",img)[1].tobytes(),data)
    assert len(data["points"]) == 2
    assert [p["position"]["y"]*300 for p in data["points"]] == pytest.approx([100,150],abs=3)


def test_general_csv_exports_respect_selected_sheet():
    import csv
    wb = Workbook()
    for sheet, value in [(wb.active, 20), (wb.create_sheet("Target"), 10)]:
        sheet.append(["Category", "Value"])
        sheet.append(["A", value])
        sheet.append(["B", 30])
    stream = io.BytesIO()
    wb.save(stream)
    chart = {"points": [{"category": "A", "value": 9}, {"category": "B", "value": 30}]}
    data = auto_compare(stream.getvalue(), "test.xlsx", chart, sheet="Target")
    source = list(csv.DictReader(io.StringIO(data["source_csv"])))
    diff = list(csv.DictReader(io.StringIO(data["comparison_csv"])))
    assert float(source[0]["value"]) == 10
    assert source[0]["sheet"] == "Target"
    assert float(diff[0]["difference"]) == -1
    assert float(diff[0]["absolute_error"]) == 1
    assert float(diff[0]["relative_error"]) == pytest.approx(.1)
    assert data["mape"] == pytest.approx(.05)
    with pytest.raises(ValueError, match="工作表"):
        auto_compare(stream.getvalue(), "test.xlsx", chart, sheet="Missing")


def test_matrix_columns_match_image_categories():
    wb = Workbook()
    wb.active.append(["Item", "East", "West"])
    wb.active.append(["Alpha", 10, 20])
    wb.active.append(["Beta", 30, 40])
    stream = io.BytesIO()
    wb.save(stream)
    chart = {"points": [{"category": col, "series": row, "value": n}
                        for row, n1 in [("Alpha", 10), ("Beta", 30)]
                        for col, n in [("East", n1), ("West", n1+10)]]}
    result = auto_compare(stream.getvalue(), "test.xlsx", chart)
    assert result["matched"] == 4
    assert result["mape"] == 0
    assert result["mapping"]["mode"] == "matrix"
