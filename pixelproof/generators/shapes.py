"""Shape scenes: counting, existence (hallucination probes), spatial relations, size comparison."""
from __future__ import annotations

import math
from collections import Counter

import cv2
import numpy as np

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import (COLORS, THEMES, color_mask, degrade, finish, open_mask, pick_colors,
                      regular_polygon, star_polygon, supersample)

TYPES = ["circle", "square", "triangle", "star", "hexagon"]
PLURAL = {t: t + "s" for t in TYPES}


def shape_polygon(s, scale=1.0):
    cx, cy, r, rot = s["cx"] * scale, s["cy"] * scale, s["r"] * scale, s["rot"]
    t = s["type"]
    if t == "square":
        return regular_polygon(cx, cy, r, 4, rot + math.pi / 4)
    if t == "triangle":
        return regular_polygon(cx, cy, r, 3, rot - math.pi / 2)
    if t == "hexagon":
        return regular_polygon(cx, cy, r, 6, rot)
    if t == "star":
        return star_polygon(cx, cy, r, rot)
    return None


def shape_area(s) -> float:
    if s["type"] == "circle":
        return math.pi * s["r"] ** 2
    pts = shape_polygon(s)
    return 0.5 * abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1])))


def classify_contour(cnt) -> str:
    area = cv2.contourArea(cnt)
    peri = cv2.arcLength(cnt, True)
    hull = cv2.convexHull(cnt)
    solidity = area / max(cv2.contourArea(hull), 1e-6)
    if solidity < 0.80:
        return "star"
    v = len(cv2.approxPolyDP(cnt, 0.04 * peri, True))
    if v == 3:
        return "triangle"
    if v == 4:
        return "square"
    # fill ratio vs. minimum enclosing circle: circle ~1.0, regular hexagon ~0.83
    (_, _), rad = cv2.minEnclosingCircle(cnt)
    fill = area / max(math.pi * rad ** 2, 1e-6)
    if fill > 0.895:
        return "circle"
    if fill > 0.74:
        return "hexagon"
    return "unknown"


@register
class ShapesGenerator(Generator):
    family = "shapes"
    description = "Geometric scenes probing counting, existence, spatial relations and size."

    def sample(self, rng, difficulty):
        theme = ["light", "light", "paper", "dark"][int(rng.integers(0, 4))] if difficulty > 1 else "light"
        W, H = (640, 480) if difficulty == 1 else (720, 540) if difficulty == 2 else (800, 600)
        n = int(rng.integers(*{1: (3, 7), 2: (6, 13), 3: (11, 22)}[difficulty]))
        k_colors = int(rng.integers(*{1: (2, 4), 2: (3, 5), 3: (4, 6)}[difficulty]))
        colors = pick_colors(rng, k_colors, theme)
        types = [str(x) for x in rng.choice(TYPES, size={1: 3, 2: 4, 3: 5}[difficulty], replace=False)]
        rmin, rmax = {1: (34, 52), 2: (24, 44), 3: (18, 36)}[difficulty]
        shapes, tries = [], 0
        while len(shapes) < n and tries < 4000:
            tries += 1
            r = float(rng.uniform(rmin, rmax))
            cx, cy = float(rng.uniform(r + 12, W - r - 12)), float(rng.uniform(r + 12, H - r - 12))
            if core.NAIVE or all(math.hypot(cx - s["cx"], cy - s["cy"]) > r + s["r"] + 14 for s in shapes):
                shapes.append({
                    "type": str(rng.choice(types)), "color": str(rng.choice(colors)),
                    "cx": round(cx, 1), "cy": round(cy, 1), "r": round(r, 1),
                    "rot": round(float(rng.uniform(0, 2 * math.pi)) if difficulty == 3 else 0.0, 3),
                })
        if len(shapes) < n:
            raise Reject("could not place shapes without overlap")
        return {"theme": theme, "W": W, "H": H, "colors": colors, "types": types, "shapes": shapes}

    def render(self, scene, rng, difficulty):
        W, H, t = scene["W"], scene["H"], THEMES[scene["theme"]]
        img, d, s = supersample(W, H, t["bg"])
        for sh in scene["shapes"]:
            c = COLORS[sh["color"]]
            if sh["type"] == "circle":
                d.ellipse([(sh["cx"] - sh["r"]) * s, (sh["cy"] - sh["r"]) * s,
                           (sh["cx"] + sh["r"]) * s, (sh["cy"] + sh["r"]) * s], fill=c)
            else:
                d.polygon(shape_polygon(sh, s), fill=c)
        img = finish(img, W, H)
        img, deg = degrade(img, rng, difficulty)
        return img, {"degradation": deg}

    # ------------------------------------------------------------------ questions
    def questions(self, scene, rng, difficulty):
        sh = scene["shapes"]
        colors, types = scene["colors"], scene["types"]
        by_c = Counter(s["color"] for s in sh)
        by_t = Counter(s["type"] for s in sh)
        by_ct = Counter((s["color"], s["type"]) for s in sh)
        qs: list[Question] = []

        c = str(rng.choice(colors))
        qs.append(Question("count_color", "counting", f"How many {c} shapes are in the image?", by_c[c], "int"))
        t = str(rng.choice(types))
        qs.append(Question("count_type", "counting", f"How many {PLURAL[t]} are in the image?", by_t[t], "int"))
        if difficulty >= 2:
            qs.append(Question("count_total", "counting", "How many shapes are there in total?", len(sh), "int"))
            c2, t2 = str(rng.choice(colors)), str(rng.choice(types))
            qs.append(Question("count_color_type", "counting",
                               f"How many {c2} {PLURAL[t2]} are in the image?", by_ct[(c2, t2)], "int"))

        # existence probe, balanced yes/no
        present = list(by_ct)
        absent = [(a, b) for a in colors for b in TYPES if (a, b) not in by_ct]
        want_yes = bool(rng.random() < 0.5)
        pool = present if (want_yes or not absent) else absent
        ec, et = pool[int(rng.integers(0, len(pool)))]
        qs.append(Question("exists", "existence", f"Is there a {ec} {et} in the image?",
                           "yes" if (ec, et) in by_ct else "no", "yesno", choices=["yes", "no"]))

        # spatial relation between two uniquely identifiable shapes
        uniq = [s for s in sh if by_ct[(s["color"], s["type"])] == 1]
        if len(uniq) >= 2:
            idx = rng.permutation(len(uniq))
            done = False
            for i in idx:
                for j in idx:
                    if i == j or done:
                        continue
                    a, b = uniq[i], uniq[j]
                    horiz = abs(a["cx"] - b["cx"]) >= core.g(60)
                    vert = abs(a["cy"] - b["cy"]) >= core.g(60)
                    if horiz and (not vert or rng.random() < 0.5):
                        ans = "left" if a["cx"] < b["cx"] else "right"
                        qs.append(Question("relative_lr", "spatial",
                                           f"Is the {a['color']} {a['type']} to the left or to the right of the {b['color']} {b['type']}?",
                                           ans, "choice", choices=["left", "right"]))
                        done = True
                    elif vert:
                        ans = "above" if a["cy"] < b["cy"] else "below"
                        qs.append(Question("relative_ab", "spatial",
                                           f"Is the {a['color']} {a['type']} above or below the {b['color']} {b['type']}?",
                                           ans, "choice", choices=["above", "below"]))
                        done = True
                if done:
                    break

        # size comparison: largest shape must be clearly largest
        areas = sorted(((shape_area(s), s) for s in sh), key=lambda x: -x[0])
        if len(areas) >= 2 and areas[0][0] >= (1.0 if core.NAIVE else 1.35) * areas[1][0]:
            qs.append(Question("largest_color", "comparison", "What is the colour of the largest shape?",
                               areas[0][1]["color"], "choice", choices=sorted(colors),
                               aliases={"grey": "gray", "violet": "purple"}))
        return qs

    # ------------------------------------------------------------------ verification
    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img)
        min_area = min(shape_area(s) for s in scene["shapes"]) * 0.45
        comps = []  # (color, type, cx, cy, area_px)
        checks = []
        for c in scene["colors"]:
            m = open_mask(color_mask(arr, COLORS[c]))
            n, lab, stats, cents = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
            for i in range(1, n):
                if stats[i, cv2.CC_STAT_AREA] < min_area:
                    continue
                cnts, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                comps.append((c, classify_contour(max(cnts, key=cv2.contourArea)), *cents[i], int(stats[i, cv2.CC_STAT_AREA])))

        truth_c = Counter(s["color"] for s in scene["shapes"])
        pix_c = Counter(x[0] for x in comps)
        checks.append(Check("pixel_count_by_colour", pix_c == truth_c, f"pixels={dict(pix_c)} truth={dict(truth_c)}"))

        truth_t = Counter(s["type"] for s in scene["shapes"])
        pix_t = Counter(x[1] for x in comps)
        checks.append(Check("pixel_shape_classification", pix_t == truth_t, f"pixels={dict(pix_t)} truth={dict(truth_t)}"))

        # every object localised: a blob of the right colour sits at its claimed centre
        miss = 0
        for s in scene["shapes"]:
            if not any(x[0] == s["color"] and math.hypot(x[2] - s["cx"], x[3] - s["cy"]) < 0.45 * s["r"] for x in comps):
                miss += 1
        checks.append(Check("pixel_localisation", miss == 0, f"{miss} objects not found at claimed position"))

        # re-derive every answer purely from the pixel evidence
        pix_ct = Counter((x[0], x[1]) for x in comps)
        bad = []
        for q in questions:
            got = None
            if q.template == "count_color":
                got = pix_c[q.prompt.split()[2]]
            elif q.template == "count_type":
                tname = q.prompt.split()[2][:-1]
                got = pix_t[tname]
            elif q.template == "count_total":
                got = len(comps)
            elif q.template == "count_color_type":
                w = q.prompt.split()
                got = pix_ct[(w[2], w[3][:-1])]
            elif q.template == "exists":
                w = q.prompt.rstrip("?").split()
                got = "yes" if pix_ct[(w[3], w[4])] > 0 else "no"
            elif q.template in ("relative_lr", "relative_ab"):
                w = q.prompt.rstrip("?").split()
                a = (w[2], w[3])
                b = (w[-2], w[-1])
                pa = [x for x in comps if (x[0], x[1]) == a]
                pb = [x for x in comps if (x[0], x[1]) == b]
                if len(pa) == 1 and len(pb) == 1:
                    if q.template == "relative_lr":
                        got = "left" if pa[0][2] < pb[0][2] else "right"
                    else:
                        got = "above" if pa[0][3] < pb[0][3] else "below"
            elif q.template == "largest_color":
                got = max(comps, key=lambda x: x[4])[0] if comps else None
            if got != q.answer:
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
