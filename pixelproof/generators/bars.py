"""Bar charts: extremes, value reading, comparison, thresholds, arithmetic."""
from __future__ import annotations

import numpy as np

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import (COLORS, THEMES, color_mask, degrade, finish, fmt_num, font, nice_axis,
                      pick_colors, supersample, text_size)
from .charts_common import draw_title, draw_value_axis
from .vocab import CATEGORY_POOLS, DIM_NAMES, METRICS

SCALES = [10, 20, 50, 100, 200, 500, 1000, 5000]


@register
class BarChartGenerator(Generator):
    family = "bars"
    description = "Bar charts probing extremes, precise value reading, comparison and arithmetic."

    def sample(self, rng, difficulty):
        theme = "light" if difficulty == 1 else ["light", "paper", "dark"][int(rng.integers(0, 3))]
        pool = list(CATEGORY_POOLS)[int(rng.integers(0, len(CATEGORY_POOLS)))]
        n = int(rng.integers(*{1: (3, 6), 2: (5, 9), 3: (7, 13)}[difficulty]))
        cats = [str(c) for c in rng.choice(CATEGORY_POOLS[pool], size=n, replace=False)]
        if pool == "months":
            cats = [c for c in CATEGORY_POOLS["months"] if c in cats]
        scale = int(rng.choice(SCALES))
        values = [int(v) for v in rng.integers(max(1, scale // 20), scale + 1, size=n)]
        orientation = "horizontal" if (difficulty == 3 and rng.random() < 0.4) else "vertical"
        multicolor = bool(difficulty >= 2 and rng.random() < 0.35)
        colors = pick_colors(rng, n if (multicolor and n <= 6) else 1, theme)
        if len(colors) == 1:
            colors = colors * n
        metric = str(rng.choice(METRICS[pool]))
        return {"theme": theme, "pool": pool, "categories": cats, "values": values, "metric": metric,
                "orientation": orientation, "colors": colors, "labels": difficulty == 1,
                "grid": difficulty < 3 or bool(rng.random() < 0.5), "W": 760, "H": 500}

    def render(self, scene, rng, difficulty):
        W, H, th = scene["W"], scene["H"], THEMES[scene["theme"]]
        cats, vals = scene["categories"], scene["values"]
        axis_max, step = nice_axis(max(vals))
        img, d, s = supersample(W, H, th["bg"])
        fs = 13 if len(cats) <= 8 else 11
        f = font(fs * s)
        vertical = scene["orientation"] == "vertical"
        if vertical:
            box = (80, 64, W - 30, H - 70)
        else:
            lw = max(text_size(d, c, f)[0] for c in cats) / s
            box = (int(lw) + 24, 64, W - 40, H - 60)
        x0, y0, x1, y1 = box
        draw_title(d, s, W, f"{scene['metric']} by {DIM_NAMES[scene['pool']]}", th)
        draw_value_axis(d, s, box, axis_max, step, th, scene["orientation"], scene["grid"])
        n = len(cats)
        span = (x1 - x0) if vertical else (y1 - y0)
        slot = span / n
        bw = slot * 0.62
        centers = []
        for i, (c, v) in enumerate(zip(cats, vals)):
            col = COLORS[scene["colors"][i]]
            mid = (x0 if vertical else y0) + slot * (i + 0.5)
            centers.append(round(mid, 2))
            if vertical:
                top = y1 - v / axis_max * (y1 - y0)
                d.rectangle([(mid - bw / 2) * s, top * s, (mid + bw / 2) * s, y1 * s - 1], fill=col)
                tw, tht = text_size(d, c, f)
                if tw / s > slot - 3 and not core.NAIVE:
                    raise Reject("category labels would overlap")
                d.text((mid * s - tw / 2, (y1 + 8) * s), c, fill=th["fg"], font=f)
                if scene["labels"]:
                    lab = fmt_num(v)
                    tw, tht = text_size(d, lab, f)
                    d.text((mid * s - tw / 2, (top - 6) * s - tht - 2 * s), lab, fill=th["fg"], font=f)
            else:
                right = x0 + v / axis_max * (x1 - x0)
                d.rectangle([x0 * s + 1, (mid - bw / 2) * s, right * s, (mid + bw / 2) * s], fill=col)
                tw, tht = text_size(d, c, f)
                if tht / s > slot - 2 and not core.NAIVE:
                    raise Reject("category labels would overlap")
                d.text(((x0 - 8) * s - tw, mid * s - tht / 2 - 2 * s), c, fill=th["fg"], font=f)
        img = finish(img, W, H)
        img, deg = degrade(img, rng, difficulty)
        return img, {"box": box, "axis_max": axis_max, "step": step, "centers": centers,
                     "bar_width": round(bw, 2), "degradation": deg}

    def questions(self, scene, rng, difficulty):
        cats, vals = scene["categories"], scene["values"]
        axis_max, _ = nice_axis(max(vals))
        margin = 0.0 if core.NAIVE else 0.05 * axis_max
        labeled = scene["labels"]
        tol = 0.5 if labeled else round(0.04 * axis_max, 3)
        order = np.argsort(vals)
        m = scene["metric"]
        qs = []
        if vals[order[-1]] - vals[order[-2]] >= margin:
            qs.append(Question("max_category", "comparison", f"In this bar chart of {m}, which category has the highest value?",
                               cats[order[-1]], "choice", choices=list(cats)))
        if vals[order[1]] - vals[order[0]] >= margin:
            qs.append(Question("min_category", "comparison", f"In this bar chart of {m}, which category has the lowest value?",
                               cats[order[0]], "choice", choices=list(cats)))
        i = int(rng.integers(0, len(cats)))
        qs.append(Question("value_of", "value_reading", f"What is the value of the bar for {cats[i]}?",
                           vals[i], "float", tolerance=tol, params={"cat": cats[i]}))
        pairs = [(a, b) for a in range(len(cats)) for b in range(len(cats)) if a < b and abs(vals[a] - vals[b]) >= margin]
        if pairs:
            a, b = pairs[int(rng.integers(0, len(pairs)))]
            if rng.random() < 0.5:
                a, b = b, a
            qs.append(Question("compare_pair", "comparison", f"Which has a higher value: {cats[a]} or {cats[b]}?",
                               cats[a] if vals[a] > vals[b] else cats[b], "choice", choices=[cats[a], cats[b]],
                               params={"a": cats[a], "b": cats[b]}))
        if difficulty >= 2:
            _, step = nice_axis(max(vals))
            cands = [k * step / 2 for k in range(1, int(2 * axis_max / step))]
            cands = [t for t in cands if all(abs(v - t) >= 0.04 * axis_max for v in vals)]
            if cands:
                t = cands[int(rng.integers(0, len(cands)))]
                qs.append(Question("count_above", "counting", f"How many bars have a value greater than {fmt_num(t)}?",
                                   int(sum(v > t for v in vals)), "int", params={"threshold": t}))
            qs.append(Question("range_diff", "reasoning", "What is the difference between the highest and the lowest bar values?",
                               max(vals) - min(vals), "float", tolerance=0.5 if labeled else round(0.06 * axis_max, 3)))
        return qs

    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img)
        x0, y0, x1, y1 = meta["box"]
        axis_max = meta["axis_max"]
        vertical = scene["orientation"] == "vertical"
        read = []
        for i, mid in enumerate(meta["centers"]):
            col = COLORS[scene["colors"][i]]
            c = int(round(mid))
            if vertical:
                strip = arr[int(y0) - 2:int(y1) + 1, c - 2:c + 3]
                m = color_mask(strip, col).mean(1) > 0.5           # per row
                run = 0
                for row in m[::-1][1:]:                            # walk upward from baseline
                    if row:
                        run += 1
                    elif run > 0:
                        break
                read.append(run / (y1 - y0) * axis_max)
            else:
                strip = arr[c - 2:c + 3, int(x0):int(x1) + 3]
                m = color_mask(strip, col).mean(0) > 0.5
                run = 0
                for colm in m[1:]:
                    if colm:
                        run += 1
                    elif run > 0:
                        break
                read.append(run / (x1 - x0) * axis_max)
        err = max(abs(a - b) for a, b in zip(read, scene["values"]))
        checks = [Check("pixel_value_readback", err <= 0.015 * axis_max,
                        f"max |pixel-read - truth| = {err:.2f} (limit {0.015 * axis_max:.2f})")]
        cats = scene["categories"]
        pv = dict(zip(cats, read))
        bad = []
        for q in questions:
            if q.template == "max_category":
                got = max(pv, key=pv.get)
            elif q.template == "min_category":
                got = min(pv, key=pv.get)
            elif q.template == "value_of":
                got = q.answer if abs(pv[q.params["cat"]] - q.answer) <= q.tolerance + 0.015 * axis_max else pv[q.params["cat"]]
            elif q.template == "compare_pair":
                got = q.params["a"] if pv[q.params["a"]] > pv[q.params["b"]] else q.params["b"]
            elif q.template == "count_above":
                got = int(sum(v > q.params["threshold"] for v in read))
            elif q.template == "range_diff":
                rd = max(read) - min(read)
                got = q.answer if abs(rd - q.answer) <= 0.03 * axis_max else rd
            else:
                got = q.answer
            if got != q.answer:
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
            # provable = pixel evidence separates the answer by more than 2x the measurement tolerance
            sep, srt = 0.03 * axis_max, sorted(read)
            amb = ((q.template == "max_category" and srt[-1] - srt[-2] < sep) or
                   (q.template == "min_category" and srt[1] - srt[0] < sep) or
                   (q.template == "compare_pair" and abs(pv[q.params["a"]] - pv[q.params["b"]]) < sep) or
                   (q.template == "count_above" and any(abs(v - q.params["threshold"]) < 0.015 * axis_max for v in read)))
            if amb:
                bad.append(f"{q.template}: ambiguous, pixel evidence separates options by < {sep:.1f}")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
