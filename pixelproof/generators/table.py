"""Rendered data tables: cell lookup (OCR), argmax, filtering/counting and column arithmetic.

Verification uses a small template-matching OCR (glyph templates of the known font) to read every
numeric cell back from the pixels, so a rendering bug that garbles a number is caught.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import THEMES, degrade, font, text_size
from .vocab import PEOPLE

COLUMNS = [
    ("Age", 19, 64, 0), ("Score", 10, 100, 0), ("Salary (k)", 25, 240, 0), ("Orders", 0, 480, 0),
    ("Rating", 10, 50, 1), ("Steps (k)", 2, 25, 0), ("Hours", 1, 60, 0),
]
GLYPHS = "0123456789."


def _fmt(v, dec):
    return f"{v:.1f}" if dec else str(int(v))


class GlyphOCR:
    """Template OCR for digits/decimal point in a known font at a known size.

    Glyphs are segmented by column projection, then each glyph is matched against anti-aliased
    templates with normalised cross-correlation (cv2.matchTemplate).
    """

    def __init__(self, size):
        self.size = size
        self.templates = {}
        f = font(size)
        for g in GLYPHS:
            im = Image.new("L", (size * 2, size * 2), 0)
            ImageDraw.Draw(im).text((4, 4), g, fill=255, font=f)
            a = np.asarray(im).astype(np.float32) / 255
            ys, xs = np.where(a > 0.35)
            self.templates[g] = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

    def _match(self, ink, x, x2):
        """Best (glyph, score) for ink columns [x, x2)."""
        import cv2

        sub = ink[:, x:x2]
        ys = np.where((sub > 0.35).any(1))[0]
        if len(ys) == 0:
            return "", 0.0
        gh, gw = ys.max() - ys.min() + 1, x2 - x
        if gh <= max(3, self.size * 0.25) and gw <= max(4, self.size * 0.3):
            return ".", 1.0
        y0, y1 = max(ys.min() - 2, 0), min(ys.max() + 3, ink.shape[0])
        patch = np.pad(sub[y0:y1], 2).astype(np.float32)
        best, bs = "?", -2.0
        for g, t in self.templates.items():
            if g == "." or abs(t.shape[1] - gw) > 2 or abs(t.shape[0] - gh) > 2:
                continue
            if t.shape[0] > patch.shape[0] or t.shape[1] > patch.shape[1]:
                continue
            sc = float(cv2.matchTemplate(patch, t, cv2.TM_CCOEFF_NORMED).max())
            if sc > bs:
                best, bs = g, sc
        return best, bs

    def read(self, ink: np.ndarray) -> str:
        """`ink` is a float map in [0,1] (1 = text colour)."""
        cols = (ink > 0.35).any(0)
        maxw = max(t.shape[1] for t in self.templates.values())
        out, x = [], 0
        while x < len(cols):
            if not cols[x]:
                x += 1
                continue
            x2 = x
            while x2 < len(cols) and cols[x2]:
                x2 += 1
            if x2 - x > maxw + 2:          # touching glyphs: choose the best split point
                best = None
                for k in range(x + 3, x2 - 2):
                    (g1, s1), (g2, s2) = self._match(ink, x, k), self._match(ink, k, x2)
                    if best is None or s1 + s2 > best[0]:
                        best = (s1 + s2, g1 + g2)
                out.append(best[1] if best and best[0] > 1.2 else "?")
            else:
                g, sc = self._match(ink, x, x2)
                out.append(g if sc > 0.6 else "?")
            x = x2
        return "".join(out)


@register
class TableGenerator(Generator):
    family = "table"
    description = "Rendered tables probing OCR lookup, argmax, filtering and multi-step arithmetic."

    def sample(self, rng, difficulty):
        theme = "light" if difficulty == 1 else ["light", "paper", "dark"][int(rng.integers(0, 3))]
        nrows = int(rng.integers(*{1: (4, 6), 2: (6, 10), 3: (10, 15)}[difficulty]))
        ncols = {1: 2, 2: 3, 3: int(rng.integers(3, 5))}[difficulty]
        cols = [COLUMNS[i] for i in rng.choice(len(COLUMNS), size=ncols, replace=False)]
        names = [str(x) for x in rng.choice(PEOPLE, size=nrows, replace=False)]
        data = {}
        for (cn, lo, hi, dec) in cols:
            v = rng.integers(lo, hi + 1, size=nrows)
            data[cn] = [round(float(x) / 10, 1) if dec else int(x) for x in v]
        return {"theme": theme, "names": names, "columns": [c[0] for c in cols], "decimals": {c[0]: c[3] for c in cols},
                "data": data, "font_size": {1: 17, 2: 15, 3: 13}[difficulty], "zebra": difficulty >= 2}

    def render(self, scene, rng, difficulty):
        th = THEMES[scene["theme"]]
        fs = scene["font_size"]
        f, fb = font(fs), font(fs, bold=True)
        tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        headers = ["Name"] + scene["columns"]
        colw = []
        for j, h in enumerate(headers):
            cells = scene["names"] if j == 0 else [_fmt(v, scene["decimals"][h]) for v in scene["data"][h]]
            colw.append(max([text_size(tmp, h, fb)[0]] + [text_size(tmp, c, f)[0] for c in cells]) + 2 * 14)
        rowh = int(fs * 2.0)
        W = sum(colw) + 60
        H = rowh * (len(scene["names"]) + 1) + 60
        img = Image.new("RGB", (W, H), th["bg"])
        d = ImageDraw.Draw(img)
        x0, y0 = 30, 30
        head_bg = (37, 99, 235) if scene["theme"] != "dark" else (60, 70, 110)
        zebra = tuple(int(c * 0.94 + 255 * 0.06) if scene["theme"] == "dark" else int(c * 0.955) for c in th["bg"])
        d.rectangle([x0, y0, x0 + sum(colw), y0 + rowh], fill=head_bg)
        cells_meta = []
        x = x0
        for j, h in enumerate(headers):
            tw, tht = text_size(d, h, fb)
            d.text((x + 14, y0 + (rowh - fs) / 2 - 2), h, fill=(255, 255, 255), font=fb)
            x += colw[j]
        for i, nm in enumerate(scene["names"]):
            yy = y0 + rowh * (i + 1)
            if scene["zebra"] and i % 2 == 1:
                d.rectangle([x0, yy, x0 + sum(colw), yy + rowh], fill=zebra)
            x = x0
            for j, h in enumerate(headers):
                txt = nm if j == 0 else _fmt(scene["data"][h][i], scene["decimals"][h])
                tw, _ = text_size(d, txt, f)
                tx = x + 14 if j == 0 else x + colw[j] - 14 - tw
                d.text((tx, yy + (rowh - fs) / 2 - 2), txt, fill=th["fg"], font=f)
                if j > 0:
                    cells_meta.append({"row": i, "col": h, "box": [x + 4, yy + 2, x + colw[j] - 4, yy + rowh - 2]})
                x += colw[j]
            d.line([x0, yy, x0 + sum(colw), yy], fill=th["grid"], width=1)
        d.rectangle([x0, y0, x0 + sum(colw), y0 + rowh * (len(scene["names"]) + 1)], outline=th["axis"], width=1)
        img, deg = degrade(img, rng, difficulty)
        return img, {"cells": cells_meta, "degradation": deg}

    def questions(self, scene, rng, difficulty):
        names, cols, data = scene["names"], scene["columns"], scene["data"]
        qs = []
        c = cols[int(rng.integers(0, len(cols)))]
        i = int(rng.integers(0, len(names)))
        dec = scene["decimals"][c]
        qs.append(Question("lookup", "ocr_lookup", f"In the table, what is the {c} of {names[i]}?", data[c][i], "float",
                           tolerance=0.01, params={"col": c, "row": i}))
        c2 = cols[int(rng.integers(0, len(cols)))]
        v = data[c2]
        if core.NAIVE or sorted(v)[-1] != sorted(v)[-2]:
            qs.append(Question("argmax", "comparison", f"Which person has the highest {c2}?", names[int(np.argmax(v))],
                               "choice", choices=list(names), params={"col": c2}))
        if (core.NAIVE or sorted(v)[0] != sorted(v)[1]) and difficulty >= 2:
            qs.append(Question("argmin", "comparison", f"Which person has the lowest {c2}?", names[int(np.argmin(v))],
                               "choice", choices=list(names), params={"col": c2}))
        c3 = cols[int(rng.integers(0, len(cols)))]
        v3 = data[c3]
        lo, hi = min(v3), max(v3)
        cands = sorted({round(lo + (hi - lo) * k / 8, 0 if not scene["decimals"][c3] else 1) for k in range(1, 8)})
        cands = [t for t in cands if t not in v3]
        if cands:
            t = cands[int(rng.integers(0, len(cands)))]
            tt = _fmt(t, scene["decimals"][c3])
            qs.append(Question("count_greater", "counting", f"How many people have a {c3} greater than {tt}?",
                               int(sum(x > t for x in v3)), "int", params={"col": c3, "threshold": t}))
        if difficulty >= 2:
            c4 = cols[int(rng.integers(0, len(cols)))]
            tot = round(sum(data[c4]), 1)
            qs.append(Question("column_sum", "reasoning", f"What is the total {c4} of all people in the table?",
                               int(tot) if not scene["decimals"][c4] else tot, "float", tolerance=0.01, params={"col": c4}))
        return qs

    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img).astype(np.int32)
        bg = np.array(THEMES[scene["theme"]]["bg"])
        fg = np.array(THEMES[scene["theme"]]["fg"])
        ocr = GlyphOCR(scene["font_size"])
        read = {c: [None] * len(scene["names"]) for c in scene["columns"]}
        wrong = []
        for cell in meta["cells"]:
            x0, y0, x1, y1 = cell["box"]
            crop = arr[y0:y1, x0:x1]
            # ink = pixels closer to the text colour than to any background shade
            # ink intensity = projection of each pixel onto the bg->fg colour axis
            axis = (fg - bg).astype(np.float32)
            ink = np.clip(((crop - bg) * axis).sum(-1) / float((axis ** 2).sum()), 0, 1)
            txt = ocr.read(ink)
            dec = scene["decimals"][cell["col"]]
            truth = _fmt(scene["data"][cell["col"]][cell["row"]], dec)
            try:
                read[cell["col"]][cell["row"]] = float(txt)
            except ValueError:
                pass
            if txt != truth:
                wrong.append(f"r{cell['row']}/{cell['col']}: ocr '{txt}' vs '{truth}'")
        checks = [Check("pixel_ocr_readback", not wrong, f"{len(meta['cells']) - len(wrong)}/{len(meta['cells'])} numeric cells read back"
                        + ("; " + "; ".join(wrong[:3]) if wrong else ""))]
        if wrong:
            return checks
        bad = []
        names = scene["names"]
        for q in questions:
            p = q.params
            if q.template == "lookup":
                got = read[p["col"]][p["row"]]
            elif q.template == "argmax":
                got = names[int(np.argmax(read[p["col"]]))]
            elif q.template == "argmin":
                got = names[int(np.argmin(read[p["col"]]))]
            elif q.template == "count_greater":
                got = int(sum(x > p["threshold"] for x in read[p["col"]]))
            elif q.template == "column_sum":
                got = round(sum(read[p["col"]]), 1)
            else:
                got = q.answer
            if (isinstance(got, float) and abs(got - float(q.answer)) > 1e-6) or (not isinstance(got, float) and got != q.answer):
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
            col = read.get(p.get("col"), [])
            if q.template in ("argmax", "argmin") and len(col) > 1:
                srt = sorted(col)
                if (q.template == "argmax" and srt[-1] == srt[-2]) or (q.template == "argmin" and srt[0] == srt[1]):
                    bad.append(f"{q.template}: ambiguous, tie in {p['col']}")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
