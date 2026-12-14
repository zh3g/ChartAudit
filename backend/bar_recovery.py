"""Recover missing linear bar readings from independent OCR and filled-bar evidence."""

from __future__ import annotations

import logging
import re
from math import isfinite

import cv2
import numpy as np


def _labels(ocr):
    for corners, text, confidence in ocr:
        if confidence < 0.85:
            continue
        x, y = np.mean(corners, axis=0)
        # For slanted category text, the corner closest to the axis
        # locates the tick more reliably than the midpoint of a long word.
        if any(c.isalpha() for c in text) and abs(corners[1][1] - corners[0][1]) > 12:
            x = min(corners, key=lambda pt: pt[1])[0]
        yield float(x), float(y), text.strip()


def _axis(labels, axis, length, cross, center):
    """Require three matching, aligned printed ticks and an unambiguous linear fit."""
    horizontal = axis["value_axis"] == "x"
    ticks = axis["ticks"]
    expected = {t["value"]: t["coordinate"] for t in ticks}
    if len(expected) < 3 or len(expected) != len(ticks) or 0 not in expected:
        return
    coords = np.array([expected[v] for v in sorted(expected)])
    direction = 1 if horizontal else -1
    if not np.all((coords >= 0) & (coords <= 1)) or not np.all(
        np.diff(coords) * direction > 0
    ):
        return
    candidates = []
    for x, y, text in labels:
        text = text.replace("−", "-").replace(" ", "").rstrip("-")
        if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text):
            continue
        v = float(text)
        along, side = (x, y) if horizontal else (y, x)
        if v in expected and (side > center if horizontal else side < center):
            candidates.append((side, v, along))
    fits = {}
    for loc, _, _ in candidates:
        group = [
            (v, p)
            for side, v, p in candidates
            if abs(loc - side) <= max(12, cross * 0.04)
        ]
        if len(group) < 3 or len(dict(group)) != len(group):
            continue
        values, px = map(np.array, zip(*sorted(group)))
        if np.ptp(px) < max(24, length * 0.15) or not np.all(
            np.diff(px) * direction > 2
        ):
            continue
        slope, origin = np.polyfit(values, px, 1)
        if max(abs(slope * values + origin - px)) > max(2.1, np.ptp(px) * 0.009):
            continue
        if abs(origin / length - expected[0]) > 0.23 or not 0 <= origin < length:
            continue
        if np.median([abs(expected[v] - p / length) for v, p in group]) > (
            0.30 if len(group) >= 5 else 0.18
        ):
            continue
        fits[tuple(sorted(group))] = (
            float(slope),
            float(origin),
            float(np.min(np.diff(values))),
        )
    if not fits:
        return
    best = max(fits, key=len)
    if sum(len(k) == len(best) for k in fits) != 1:
        return
    return (*fits[best], best)


def _rectangles(image, horizontal):
    """Isolate wide solid interiors, excluding thin grid lines, whiskers and text."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    for mask in (
        (np.ptp(image, axis=2) > 55) & (hsv[:, :, 2] > 55),
        (hsv[:, :, 1] <= 48) & (hsv[:, :, 2] < 205),
    ):
        mask = np.ascontiguousarray(mask.T if horizontal else mask, dtype=np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 1), np.uint8))
        opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        for x, y, w, h, n in cv2.connectedComponentsWithStats(opened)[2][1:]:
            if w < 8 or h < 10 or n < 0.68 * w * h:
                continue
            solid = np.flatnonzero(opened[y : y + h, x : x + w].sum(1) >= w * 0.62)
            if len(solid) >= h * 0.72:
                yield (
                    float(x + (w - 1) / 2),
                    int(w),
                    float(y + solid[0]),
                    float(y + solid[-1] + 1),
                )


def _eligible(row):
    return (
        row.get("chart_type") == "bar"
        and row.get("chart_value") is None
        and row.get("confidence_level") in ("medium", "high")
        and row.get("category") not in ("", "未知", "unknown", "?", None)
        and row.get("series") not in ("未知", "unknown", "?")
        and row.get("position")
        and row.get("axis", {}).get("scale") == "linear"
    )


def _recover(row, labels, rectangles, width, height, peers):
    axis = row["axis"]
    dim = axis["value_axis"]
    across = "y" if dim == "x" else "x"
    length, cross = (width, height) if dim == "x" else (height, width)
    pos = row["position"]
    if not all(isfinite(pos[d]) and 0 <= pos[d] <= 1 for d in ("x", "y")):
        return
    center = cross * pos[across]
    fit = _axis(labels, axis, length, cross, center)
    if not fit:
        return
    slope, origin, step, ticks = fit
    # Dense charts sometimes shift a category by a full bar. Only anchor to
    # a unique long label below the axis, allowing a clipped initial character.
    name = "".join(row["category"].casefold().split())
    if dim == "y" and len(name) >= 7 and row["series"] == "单系列":
        matches = [
            x
            for x, y, t in labels
            if y > origin and "".join(t.casefold().split()) in (name, name[1:])
        ]
        if len(matches) == 1 and abs(matches[0] - center) < 0.13 * cross:
            center = matches[0]
    # The text of a grouped horizontal bar is centered on the group.
    # Preserve the model's within-group ordering, not its absolute offset.
    if dim == "x" and row["series"] != "单系列":
        norm = lambda t: "".join(t.casefold().split())
        names = [
            y for x, y, t in labels if x < origin and norm(t) == norm(row["category"])
        ]
        group = [
            r["position"]["y"]
            for r in peers
            if r.get("category") == row["category"] and r.get("position")
        ]
        if (
            len(names) == 1
            and len(group) > 1
            and abs(names[0] / cross - np.mean(group)) < 0.08
        ):
            center += names[0] - np.mean(group) * cross
    options = []
    for x, w, top, bottom in rectangles:
        if abs(x - center) > max(w * 0.55, 0.022 * cross):
            continue
        base, tip = sorted((top, bottom), key=lambda v: abs(v - origin))
        if (
            abs(base - origin) > max(5, 0.025 * length)
            or abs(tip - length * pos[dim])
            > (0.19 if len(ticks) >= 5 else 0.14) * length
        ):
            continue
        value = (tip - origin) / slope
        lo, hi = ticks[0][0], ticks[-1][0]
        extra = max(lo - value, value - hi, 0.0)
        if extra > step or abs(value * slope) < 12:
            continue
        options.append((x, tip, value, extra))
    if len(options) != 1:
        return
    x, tip, value, extra = options[0]
    return dict(
        chart_value=float(value),
        value_source="estimated",
        status="review",
        position={dim: tip / length, across: x / cross},
        axis={
            **axis,
            "ticks": [dict(value=v, coordinate=p / length) for v, p in ticks],
        },
        tick_extrapolated=bool(extra),
        reason="原读数待复核。OCR 复核 %d 个刻度，按实心柱端估读%s，请核对。"
        % (len(ticks), "（刻度外推）" if extra else ""),
        recovery={
            "original_reason": row.get("reason"),
            "original_position": pos,
            "original_axis": axis,
            "method": "ocr_solid_bar",
        },
    )


def recover_missing(image_bytes, rows):
    """Only add review candidates. Never replace a number or read source data."""
    pending = [r for r in rows if _eligible(r)]
    if not pending:
        return
    try:
        from .ocr_engine import recognize

        im = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        labels = list(_labels(recognize(im)[0] or []))
        rects = {
            d: list(_rectangles(im, d == "x"))
            for d in {r["axis"]["value_axis"] for r in pending}
        }
        proposals = []
        for row in pending:
            rec = _recover(
                row,
                labels,
                rects[row["axis"]["value_axis"]],
                im.shape[1],
                im.shape[0],
                rows,
            )
            if rec:
                proposals.append((row, rec))
        for row, rec in proposals:
            if sum(v["position"] == rec["position"] for _, v in proposals) == 1:
                row.update(rec)
    except Exception:
        logging.getLogger(__name__).warning(
            "Optional OCR bar recovery unavailable", exc_info=True
        )
