"""Reconcile side-by-side linear bar plots with filled rectangles in the crop."""
import cv2
import numpy as np


def measured_columns(gray, frame):
    left, right = frame["x_plot_span"]
    base = frame["y_baseline_top"]
    top = frame["y_top_spine"]
    height = base - top
    if height < 45 or right-left < 20:
        return []
    strip = gray[base-round(.12*height):base-round(.04*height), left+4:right]
    cols = np.flatnonzero(np.median(strip, axis=0) < 230) + left + 4
    bars = []
    for run in np.split(cols, np.flatnonzero(np.diff(cols) > 1)+1):
        if len(run) < max(5, .035*(right-left)):
            continue
        # Require both walls to persist. A central whisker or scattered dots
        # above the rectangle must not move the measured top edge.
        body = (gray[top:base, run] < 205).mean(axis=1) >= .94
        gaps = np.flatnonzero(~body)
        start = int(gaps[-1]+1) if gaps.size else 0
        if start < 1 or height-start < .12*height:
            return []
        bars.append((float(run.mean()), top+start, len(run)))
    return bars


def reconcile_plots(image, observation):
    info = observation.get("cv_refinement") or {}
    frames = info.get("axes") or {}
    if len(frames) < 2 or observation.get("chart_type") not in ("bar", "grouped_bar"):
        return
    axes = observation.get("y_axes")
    if not isinstance(axes, dict) or set(frames) != set(axes):
        return
    if image is None or any(not frame.get("ok") or not frame.get("x_plot_span")
                            or any(frame.get(k) is None for k in ("x_spine", "y_baseline_top", "y_top_spine"))
                            for frame in frames.values()):
        return
    points = observation.get("points") or []
    hints = [p.get("vlm_position_x_ratio", p.get("position_x_ratio")) for p in points]
    if any(not isinstance(x, (int,float)) or not 0 <= x <= 1 for x in hints):
        return
    if any(p.get("value_source") != "axis_position" for p in points):
        return
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    columns = []
    previous_right = -1
    for key, frame in sorted(frames.items(), key=lambda pair: pair[1]["x_spine"]):
        left, right = frame["x_plot_span"]
        if not (previous_right < left < right <= w and
                0 <= frame["y_top_spine"] < frame["y_baseline_top"] <= h):
            return
        previous_right = right
        axis = axes[key]
        if axis.get("scale") != "linear" or axis.get("baseline_value") != 0:
            return
        bars = measured_columns(gray, frame)
        widths = [b[2] for b in bars]
        if len(bars) < 2 or max(widths) > 1.5*min(widths):
            return
        columns.extend((key,x,y) for x,y,_ in bars)
    if len(columns) != len(points) or len(set(hints)) != len(points):
        return
    ordered = sorted(range(len(points)), key=hints.__getitem__)
    for index, (key,x,y) in zip(ordered,columns):
        point = points[index]
        point.setdefault("vlm_position_x_ratio", hints[index])
        point.setdefault("vlm_position_y_ratio", point.get("position_y_ratio"))
        point.update(axis_id=key, position_x_ratio=round(x/w,7),
                     position_y_ratio=round(y/h,7), cv_position_y_ratio=round(y/h,7),
                     note="按独立绘图区内的实心柱边界定位柱顶与中心")
    info.update(points_refined=len(points), points_skipped=0, measured_columns=len(points))
