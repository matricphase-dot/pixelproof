"""Pie charts: part-to-whole reasoning, extremes, percentage estimation."""
from __future__ import annotations

import math

import numpy as np

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import COLORS, THEMES, color_mask, degrade, finish, font, pick_colors, supersample, text_size
from .charts_common import draw_title
from .vocab import CATEGORY_POOLS

TOPICS = {
    "fruits": ["Fruit sales share", "Favourite fruit (survey)", "Export mix by fruit"],
    "cities": ["Delivery orders by city", "Share of new users by city", "Store revenue split"],
    "products": ["Sales share by product", "Support tickets by product", "Warehouse space by product"],
    "teams": ["Fan votes", "Share of league points", "Merchandise sales by team"],
    "languages": ["Favourite language (dev survey)", "Share of new repos", "Job posts by language"],
}


@register
class PieChartGenerator(Generator):
    family = "pie"
    description = "Pie charts probing part-to-whole estimation, extremes and percentage arithmetic."

    def sample(self, rng, difficulty):
        theme = "light" if difficulty == 1 else ["light", "paper", "dark"][int(rng.integers(0, 3))]
        n = int(rng.integers(*{1: (3, 5), 2: (4, 6), 3: (5, 7)}[difficulty]))
        pool = str(rng.choice([p for p in CATEGORY_POOLS if p != "months"]))
        names = [str(x) for x in rng.choice(CATEGORY_POOLS[pool], size=n, replace=False)]
        raw = rng.dirichlet(np.ones(n) * 1.6)
        pct = np.maximum(np.round(raw * 100).astype(int), 1 if core.NAIVE else 5)
        pct[int(np.argmax(pct))] += 100 - int(pct.sum())
        if pct.min() < 5 and not core.NAIVE:
            raise Reject("slice too small to see")
        colors = pick_colors(rng, n, theme)
        start = float(rng.uniform(0, 360)) if difficulty == 3 else -90.0
        return {"theme": theme, "names": names, "pct": [int(x) for x in pct], "colors": colors,
                "start": round(start, 2), "show_pct": difficulty == 1, "topic": str(rng.choice(TOPICS[pool])), "W": 760, "H": 500}

    def render(self, scene, rng, difficulty):
        W, H, th = scene["W"], scene["H"], THEMES[scene["theme"]]
        img, d, s = supersample(W, H, th["bg"])
        draw_title(d, s, W, scene["topic"], th)
        cx, cy, R = 270, 275, 185
        a = scene["start"]
        for p, c in zip(scene["pct"], scene["colors"]):
            d.pieslice([(cx - R) * s, (cy - R) * s, (cx + R) * s, (cy + R) * s], a, a + p * 3.6, fill=COLORS[c])
            a += p * 3.6
        f = font(15 * s)
        ly = cy - len(scene["names"]) * 17
        for nm, p, c in zip(scene["names"], scene["pct"], scene["colors"]):
            d.rectangle([505 * s, ly * s, 525 * s, (ly + 20) * s], fill=COLORS[c])
            lab = f"{nm} ({p}%)" if scene["show_pct"] else nm
            d.text((535 * s, (ly + 1) * s), lab, fill=th["fg"], font=f)
            ly += 34
        img = finish(img, W, H)
        img, deg = degrade(img, rng, difficulty)
        return img, {"center": (cx, cy), "radius": R, "degradation": deg}

    def questions(self, scene, rng, difficulty):
        names, pct = scene["names"], scene["pct"]
        tol = 0.5 if scene["show_pct"] else 4.0
        o = np.argsort(pct)
        qs = []
        if pct[o[-1]] - pct[o[-2]] >= core.g(4):
            qs.append(Question("largest_slice", "comparison", "Which category has the largest share of the pie?",
                               names[o[-1]], "choice", choices=list(names)))
        if pct[o[1]] - pct[o[0]] >= core.g(3):
            qs.append(Question("smallest_slice", "comparison", "Which category has the smallest share of the pie?",
                               names[o[0]], "choice", choices=list(names)))
        i = int(rng.integers(0, len(names)))
        qs.append(Question("percent_of", "value_reading", f"Approximately what percentage of the pie is {names[i]}?",
                           pct[i], "float", tolerance=tol, params={"name": names[i]}))
        pairs = [(a, b) for a in range(len(names)) for b in range(len(names)) if a != b and abs(50 - pct[a] - pct[b]) >= core.g(6)]
        if pairs and difficulty >= 2:
            a, b = pairs[int(rng.integers(0, len(pairs)))]
            qs.append(Question("pair_over_half", "reasoning", f"Do {names[a]} and {names[b]} together make up more than half of the pie?",
                               "yes" if pct[a] + pct[b] > 50 else "no", "yesno", choices=["yes", "no"],
                               params={"a": names[a], "b": names[b]}))
        pairs = [(a, b) for a in range(len(names)) for b in range(len(names)) if a < b and abs(pct[a] - pct[b]) >= core.g(4)]
        if pairs:
            a, b = pairs[int(rng.integers(0, len(pairs)))]
            qs.append(Question("compare_slices", "comparison", f"Which is larger: {names[a]} or {names[b]}?",
                               names[a] if pct[a] > pct[b] else names[b], "choice", choices=[names[a], names[b]],
                               params={"a": names[a], "b": names[b]}))
        return qs

    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img)
        (cx, cy), R = meta["center"], meta["radius"]
        yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
        disk = (xx - cx) ** 2 + (yy - cy) ** 2 <= (R * 0.97) ** 2
        counts = [int((color_mask(arr, COLORS[c]) & disk).sum()) for c in scene["colors"]]
        tot = max(sum(counts), 1)
        read = [100 * c / tot for c in counts]
        err = max(abs(a - b) for a, b in zip(read, scene["pct"]))
        coverage = tot / disk.sum()
        checks = [Check("pixel_area_readback", err <= 1.2, f"max |pixel-share - truth| = {err:.2f} pp"),
                  Check("pixel_coverage", coverage > 0.97, f"{coverage:.1%} of the disk attributed to slice colours")]
        pv = dict(zip(scene["names"], read))
        bad = []
        for q in questions:
            p = q.params
            if q.template == "largest_slice":
                got = max(pv, key=pv.get)
            elif q.template == "smallest_slice":
                got = min(pv, key=pv.get)
            elif q.template == "percent_of":
                got = q.answer if abs(pv[p["name"]] - q.answer) <= 1.2 else pv[p["name"]]
            elif q.template == "pair_over_half":
                got = "yes" if pv[p["a"]] + pv[p["b"]] > 50 else "no"
            elif q.template == "compare_slices":
                got = p["a"] if pv[p["a"]] > pv[p["b"]] else p["b"]
            else:
                got = q.answer
            if got != q.answer:
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
            srt = sorted(read)
            amb = ((q.template == "largest_slice" and srt[-1] - srt[-2] < 2.4) or
                   (q.template == "smallest_slice" and srt[1] - srt[0] < 2.4) or
                   (q.template == "compare_slices" and abs(pv[p["a"]] - pv[p["b"]]) < 2.4) or
                   (q.template == "pair_over_half" and abs(pv[p["a"]] + pv[p["b"]] - 50) < 2.4) or
                   (q.template == "percent_of" and min(read) < 2.5))
            if amb:
                bad.append(f"{q.template}: ambiguous, slices separated by < 2.4 pp (2x measurement tolerance) or a slice is too thin to see")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
