"""Multi-series line charts: peaks, trends, cross-series comparison, value reading."""
from __future__ import annotations

import numpy as np

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import (COLORS, THEMES, color_mask, degrade, finish, fmt_num, font, nice_axis,
                      pick_colors, supersample, text_size)
from .charts_common import draw_title, draw_value_axis
from .vocab import SERIES_NAMES

SCALES = [20, 50, 100, 200, 500, 1000]


@register
class LineChartGenerator(Generator):
    family = "lines"
    description = "Line charts probing peaks, trends, cross-series comparison and value reading."

    def sample(self, rng, difficulty):
        theme = "light" if difficulty == 1 else ["light", "paper", "dark"][int(rng.integers(0, 3))]
        npts = int(rng.integers(*{1: (5, 7), 2: (7, 10), 3: (9, 13)}[difficulty]))
        nser = {1: 1, 2: 2, 3: int(rng.integers(3, 5))}[difficulty]
        start = int(rng.integers(2008, 2026 - npts + 1))
        years = [str(start + i) for i in range(npts)]
        scale = int(rng.choice(SCALES))
        series = {}
        names = [str(x) for x in rng.choice(SERIES_NAMES, size=nser, replace=False)]
        for nm in names:
            v = float(rng.uniform(0.2, 0.8)) * scale
            vals = []
            for _ in range(npts):
                v = v + float(rng.normal(0, 0.16 * scale))
                if v > 0.95 * scale:
                    v = 1.9 * scale - v      # reflect instead of clipping (no flat plateaus)
                v = max(v, 0.05 * scale + abs(float(rng.normal(0, 0.03 * scale))))
                vals.append(int(round(v)))
            series[nm] = vals
        # de-occlusion: push series apart at every tick (keeps shapes random but readable)
        gap = 0.075 * scale
        for i in range(npts):
            order = sorted(names, key=lambda nm_: series[nm_][i])
            for a, b in zip(order, order[1:]):
                if series[b][i] - series[a][i] < gap and not core.NAIVE:
                    series[b][i] = int(round(series[a][i] + gap))
        axis_max, _ = nice_axis(max(max(v) for v in series.values()))
        # readability guard: series must not coincide at any tick (no occlusion)
        for i in range(npts):
            col = sorted(series[n][i] for n in names)
            if any(b - a < 0.05 * axis_max for a, b in zip(col, col[1:])) and not core.NAIVE:
                raise Reject("series overlap at a tick (occlusion)")
        colors = pick_colors(rng, nser, theme)
        unit = str(rng.choice(["Revenue (Rs lakh)", "Active users (k)", "Rainfall (mm)", "Exports (tonnes)", "Downloads (k)"]))
        return {"theme": theme, "years": years, "series": series, "colors": dict(zip(names, colors)), "unit": unit,
                "markers": difficulty < 3, "grid": difficulty < 3 or bool(rng.random() < 0.5), "W": 780, "H": 500}

    def render(self, scene, rng, difficulty):
        W, H, th = scene["W"], scene["H"], THEMES[scene["theme"]]
        years, series = scene["years"], scene["series"]
        axis_max, step = nice_axis(max(max(v) for v in series.values()))
        img, d, s = supersample(W, H, th["bg"])
        box = (80, 90, W - 40, H - 60)
        x0, y0, x1, y1 = box
        draw_title(d, s, W, scene["unit"] + " per year", th)
        draw_value_axis(d, s, box, axis_max, step, th, "vertical", scene["grid"])
        f = font(12 * s)
        n = len(years)
        xs = [x0 + 30 + i * (x1 - x0 - 60) / (n - 1) for i in range(n)]
        for x, yr in zip(xs, years):
            tw, _ = text_size(d, yr, f)
            d.text((x * s - tw / 2, (y1 + 9) * s), yr, fill=th["fg"], font=f)
            d.line([(x * s, y1 * s), (x * s, (y1 + 5) * s)], fill=th["axis"], width=s)
        # legend
        if len(series) > 1:
            lx = x0 + 10
            for nm in series:
                col = COLORS[scene["colors"][nm]]
                d.rectangle([lx * s, 54 * s, (lx + 22) * s, 62 * s], fill=col)
                d.text(((lx + 28) * s, 50 * s), nm, fill=th["fg"], font=f)
                lx += 28 + text_size(d, nm, f)[0] / s + 26
        for nm, vals in series.items():
            col = COLORS[scene["colors"][nm]]
            pts = [(x * s, (y1 - v / axis_max * (y1 - y0)) * s) for x, v in zip(xs, vals)]
            d.line(pts, fill=col, width=(3 if scene["markers"] else 4) * s, joint="curve")
            if scene["markers"]:
                for px, py in pts:
                    d.ellipse([px - 5 * s, py - 5 * s, px + 5 * s, py + 5 * s], fill=col)
        img = finish(img, W, H)
        img, deg = degrade(img, rng, difficulty)
        return img, {"box": box, "axis_max": axis_max, "xs": [round(x, 2) for x in xs], "degradation": deg}

    def questions(self, scene, rng, difficulty):
        years, series = scene["years"], scene["series"]
        names = list(series)
        axis_max, _ = nice_axis(max(max(v) for v in series.values()))
        qs = []
        nm = names[int(rng.integers(0, len(names)))]
        vals = series[nm]
        label = f"the {nm} series" if len(names) > 1 else "the line"
        o = np.argsort(vals)
        if vals[o[-1]] - vals[o[-2]] >= core.g(0.06) * axis_max:
            qs.append(Question("peak_year", "comparison", f"In which year did {label} reach its highest value?",
                               years[o[-1]], "choice", choices=list(years), params={"series": nm}))
        i = int(rng.integers(0, len(years)))
        qs.append(Question("value_at", "value_reading", f"What was the value of {label} in {years[i]}?",
                           vals[i], "float", tolerance=round(0.05 * axis_max, 3), params={"series": nm, "i": i}))
        pairs = [(a, b) for a in range(len(years)) for b in range(len(years)) if a < b and abs(vals[a] - vals[b]) >= core.g(0.08) * axis_max]
        if pairs:
            a, b = pairs[int(rng.integers(0, len(pairs)))]
            qs.append(Question("trend", "trend", f"Did {label} increase or decrease from {years[a]} to {years[b]}?",
                               "increase" if vals[b] > vals[a] else "decrease", "choice", choices=["increase", "decrease"],
                               params={"series": nm, "a": a, "b": b}))
        if len(names) > 1:
            cand = []
            for j in range(len(years)):
                col = sorted(((series[n][j], n) for n in names), reverse=True)
                if col[0][0] - col[1][0] >= core.g(0.08) * axis_max:
                    cand.append((j, col[0][1]))
            if cand:
                j, top = cand[int(rng.integers(0, len(cand)))]
                qs.append(Question("top_series_at", "comparison", f"Which series had the highest value in {years[j]}?",
                                   top, "choice", choices=list(names), params={"i": j}))
        if difficulty >= 2:
            ts = [k * axis_max / 10 for k in range(1, 10)]
            ts = [t for t in ts if all(abs(v - t) >= core.g(0.04) * axis_max for v in vals)]
            if ts:
                t = ts[int(rng.integers(0, len(ts)))]
                qs.append(Question("count_years_above", "counting", f"In how many years was {label} above {fmt_num(t)}?",
                                   int(sum(v > t for v in vals)), "int", params={"series": nm, "threshold": t}))
        return qs

    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img)
        x0, y0, x1, y1 = meta["box"]
        axis_max = meta["axis_max"]
        read = {}
        missing = 0
        th = THEMES[scene["theme"]]
        names = list(scene["series"])
        refs = np.array([COLORS[scene["colors"][n]] for n in names] + [th["bg"], th["grid"], th["fg"]], dtype=np.int32)
        sub = arr[int(y0) - 6:int(y1) + 1].astype(np.int32)
        dist = np.sqrt(((sub[:, :, None, :] - refs[None, None]) ** 2).sum(-1))   # H x W x K
        nearest = dist.argmin(-1)
        close = dist.min(-1) < 95
        for si, nm in enumerate(names):
            vals = []
            for x in meta["xs"]:
                c = int(round(x))
                hit = ((nearest[:, c - 1:c + 2] == si) & close[:, c - 1:c + 2]).any(1)
                rows = np.where(hit)[0]
                if len(rows) == 0:
                    missing += 1
                    vals.append(float("nan"))
                    continue
                py = int(y0) - 6 + float(np.median(rows))
                vals.append((y1 - py) / (y1 - y0) * axis_max)
            read[nm] = vals
        errs = [abs(a - b) for nm in read for a, b in zip(read[nm], scene["series"][nm]) if a == a]
        err = max(errs) if errs else 1e9
        checks = [Check("pixel_points_readable", missing == 0, f"{missing} data points not visible"),
                  Check("pixel_value_readback", err <= 0.025 * axis_max, f"max |pixel-read - truth| = {err:.2f} (limit {0.025 * axis_max:.2f})")]
        bad = []
        years = scene["years"]
        for q in questions:
            p = q.params
            if q.template == "peak_year":
                got = years[int(np.nanargmax(read[p["series"]]))]
            elif q.template == "value_at":
                v = read[p["series"]][p["i"]]
                got = q.answer if abs(v - q.answer) <= 0.025 * axis_max else v
            elif q.template == "trend":
                r = read[p["series"]]
                got = "increase" if r[p["b"]] > r[p["a"]] else "decrease"
            elif q.template == "top_series_at":
                got = max(read, key=lambda n: read[n][p["i"]])
            elif q.template == "count_years_above":
                got = int(sum(v > p["threshold"] for v in read[p["series"]]))
            else:
                got = q.answer
            if got != q.answer:
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
