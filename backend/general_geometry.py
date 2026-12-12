"""Refine model labels using only the pixels of a single linear plot."""
import cv2
import numpy as np


def _bars(gray, frame, count):
    x, end = frame["x_plot_span"]
    top = frame["y_top_spine"]
    base = int(frame["y_baseline_top"])
    stroke = max(1, frame["y_baseline"] - base)
    left = x + int(2 * stroke)
    roi = gray[top:base-2, left:end]
    if not roi.size:
        return []
    width = max(5, int((end-x) / count * .28))
    mask = cv2.morphologyEx((roi < 225).astype(np.uint8), cv2.MORPH_OPEN,
                            np.ones((1, width | 1), np.uint8))
    bars = []
    for l, t, w, h, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
        if t+h < len(mask)-2 or area < w*h*.65 or h < 2*stroke:
            continue
        # Ignore dots or error caps protruding above the full-width top edge.
        rows = np.flatnonzero(mask[t:t+h, l:l+w].mean(axis=1) >= .86)
        if rows.size:
            bars.append((float(left+l+(w-1)/2), float(top+t+rows[0]+stroke)))
    return sorted(bars)


def _rings(img, frame):
    # Holes enclosed by saturated lines exclude legend swatches and error bars.
    mask = (np.ptp(img, axis=2) > 75).astype(np.uint8)
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    span = frame["y_baseline"] - frame["y_top_spine"]
    rings = []
    for i, contour in enumerate(contours):
        if hierarchy[0,i,3] < 0:
            continue
        x,y,w,h = cv2.boundingRect(contour)
        if (.009*span <= w <= .06*span and .6*w <= h <= 1.5*w
                and cv2.contourArea(contour) >= .45*w*h and x > frame["x_spine"]
                and frame["y_top_spine"] <= y <= frame["y_baseline"]):
            rings.append((x+(w-1)/2, y+(h-1)/2))
    return sorted(rings)


def refine_plot(blob, data):
    from .cwh_reader.chart_reader import _bar_axes
    axis = data.get("numeric_axis")
    kind = data["chart_type"].lower()
    bar = "bar" in kind or "柱" in kind
    line = "line" in kind or "折线" in kind
    if (bar == line or not isinstance(axis, dict) or axis.get("axis") != "y"
            or axis.get("scale") != "linear" or "stack" in kind or "堆叠" in kind):
        return
    groups = {}
    for p in data["points"]:
        if p.get("value_source") == "printed" or p.get("status") == "review":
            return
        label = str(p["category"]), str(p.get("series") or "") if bar else ""
        groups.setdefault(label, []).append(p)
    if len(groups) < 2 or any(not label[0].strip() for label in groups):
        return
    ticks = sorted(axis["ticks"], key=lambda t: float(t["coordinate"]))
    values = np.array([float(t["value"]) for t in ticks])
    if len(values)<2 or not np.isfinite(values).all() or not np.all(np.diff(values)<0):
        return
    if not blob:
        return
    img = cv2.imdecode(np.frombuffer(blob,np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return
    height,width = img.shape[:2]
    gray = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
    frames = _bar_axes(gray)
    if len(frames)!=1:
        return
    frame = frames[0]
    ys = frame["tick_ys"]
    if len(ys)!=len(ticks) or (bar and values[-1]!=0):
        return
    if max(abs(y/height-float(t["coordinate"])) for y,t in zip(ys,ticks)) > .16:
        return
    if np.max(np.abs(np.polyval(np.polyfit(ys,values,1),ys)-values)) > .015*np.ptp(values):
        return
    centers = _bars(gray,frame,len(groups)) if bar else _rings(img,frame)
    if len(centers) != (len(groups) if bar else len(data["points"])):
        return
    def coord(p, dim):
        return float(p["position"][dim])
    def center_x(group):
        return np.median([coord(p,"x") for p in group])
    refined = []
    offset = 0
    for group in sorted(groups.values(),key=center_x):
        points = group[:1] if bar else sorted(group,key=lambda p: coord(p,"y"))
        segment = centers[offset:offset+len(points)]
        offset += len(points)
        if np.ptp([x for x,y in segment]) > .03*width:
            return
        for p,(x,y) in zip(points,sorted(segment,key=lambda c:c[1])):
            if abs(x/width-center_x(group)) > .15 or (not bar and abs(y/height-coord(p,"y"))>.15):
                return
            refined.append(dict(p,position=dict(x=x/width,y=y/height),value_source="axis_position"))
    axis["ticks"] = [dict(value=float(v),coordinate=float(y)/height) for v,y in zip(values,ys)]
    data.update(points=refined, geometry_method="bar_edges" if bar else "open_markers")
