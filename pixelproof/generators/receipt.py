"""GST invoices / receipts: document OCR, line-item counting, comparison, arithmetic and *audit*.

This is the family closest to real document-AI work (invoices, bills, expense claims).
About half of the medium/hard invoices contain a deliberate arithmetic inconsistency (a line amount that
isn't qty × rate, or a total that isn't subtotal + GST), and the model is asked whether the bill adds up.
That turns "can you read it?" into "can you check it?".

Verification: glyph-template OCR reads every printed number (qty, rate, amount, subtotal, GST, total)
back from the pixels. The number of line items is counted from the ink profile of the item column, and
every answer, including the audit verdict, is recomputed from the OCR'd values only.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from .. import core
from ..core import Check, Generator, Question, register
from ..render import THEMES, degrade, font, text_size
from .table import GlyphOCR

VENDORS = [
    ("Sharma General Store", "Shop 4, MG Road, Pune 411001"),
    ("Annapurna Supermart", "12 Station Road, Jaipur 302006"),
    ("Krishna Stationers", "Lane 3, Karol Bagh, New Delhi 110005"),
    ("Gupta Electronics", "88 Lamington Road, Mumbai 400007"),
    ("Metro Kirana Mart", "21 Brigade Road, Bengaluru 560025"),
    ("Lakshmi Traders", "7 Anna Salai, Chennai 600002"),
    ("Royal Medicals", "Plot 9, Sector 18, Noida 201301"),
]
ITEMS = {
    "grocery": ["Basmati Rice 5kg", "Toor Dal 1kg", "Butter 500g", "Masala Chai 250g", "Ghee 1L", "Atta 10kg",
                "Sugar 1kg", "Paneer 200g", "Biscuits Family Pack", "Mustard Oil 1L", "Poha 500g", "Cashews 250g"],
    "stationery": ["Notebook A4", "Gel Pens (10)", "Stapler", "Sticky Notes", "Geometry Box", "Highlighters (5)",
                   "Printer Paper 500", "Whiteboard Marker", "Scissors", "Glue Stick", "File Folder", "Calculator"],
    "electronics": ["USB-C Cable", "LED Bulb 9W", "Power Bank", "Earphones", "Extension Board", "Mouse",
                    "HDMI Cable", "Phone Charger", "Batteries AA (4)", "Keyboard", "Webcam", "Smart Plug"],
    "pharmacy": ["Paracetamol 500", "Vitamin C", "Hand Sanitizer", "Bandage Roll", "Cough Syrup", "ORS Pack",
                 "Thermometer", "Face Masks (10)", "Antiseptic", "Pain Balm", "Cotton Roll", "Glucose 500g"],
}
PRICE = {"grocery": (25, 900), "stationery": (10, 650), "electronics": (99, 2499), "pharmacy": (15, 450)}
PAISE = [0, 0, 0.5, 0.25, 0.75, 0.99]
GST = [5, 12, 18]


def m2(x: float) -> str:
    return f"{x:.2f}"


@register
class ReceiptGenerator(Generator):
    family = "receipt"
    description = "GST invoices probing document OCR, line-item counting, arithmetic and bill auditing."

    def sample(self, rng, difficulty):
        theme = "light" if difficulty == 1 else ["light", "paper", "paper", "dark"][int(rng.integers(0, 4))]
        cat = str(rng.choice(sorted(ITEMS)))
        n = int(rng.integers(*{1: (3, 5), 2: (4, 7), 3: (6, 10)}[difficulty]))
        names = [str(x) for x in rng.choice(ITEMS[cat], size=n, replace=False)]
        lo, hi = PRICE[cat]
        qty = [int(rng.integers(1, {1: 5, 2: 9, 3: 13}[difficulty])) for _ in range(n)]
        rate = [round(float(rng.integers(lo, hi)) + float(rng.choice(PAISE)), 2) for _ in range(n)]
        amount = [round(q * r, 2) for q, r in zip(qty, rate)]
        error = None
        if difficulty >= 2 and rng.random() < 0.5:
            if rng.random() < 0.5:
                i = int(rng.integers(0, n))
                delta = float(rng.choice([10, 100, 9, 90, 50]))
                amount[i] = round(amount[i] + delta if rng.random() < 0.6 or amount[i] <= delta else amount[i] - delta, 2)
                error = {"type": "line_amount", "row": i, "delta": delta}
            else:
                error = {"type": "total", "delta": float(rng.choice([10, 100, 1, 18, 50]))}
        sub = round(sum(amount), 2)
        g = int(rng.choice(GST))
        gst = round(sub * g / 100, 2)
        total = round(sub + gst + (error["delta"] if error and error["type"] == "total" else 0.0), 2)
        v = VENDORS[int(rng.integers(0, len(VENDORS)))]
        return {"theme": theme, "category": cat, "vendor": v[0], "address": v[1],
                "invoice_no": f"INV-2026-{int(rng.integers(100, 9999)):04d}",
                "date": f"{int(rng.integers(1, 29)):02d}/{int(rng.integers(1, 12)):02d}/2026",
                "items": names, "qty": qty, "rate": rate, "amount": amount, "subtotal": sub, "gst_rate": g,
                "gst": gst, "total": total, "error": error, "font_size": {1: 17, 2: 15, 3: 14}[difficulty],
                "zebra": difficulty >= 2}

    def render(self, scene, rng, difficulty):
        th = THEMES[scene["theme"]]
        fs = scene["font_size"]
        f, fb, fh = font(fs), font(fs, bold=True), font(fs + 7, bold=True)
        tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        n = len(scene["items"])
        cols = ["Item", "Qty", "Rate (₹)", "Amount (₹)"]
        cells = [scene["items"], [str(q) for q in scene["qty"]], [m2(r) for r in scene["rate"]], [m2(a) for a in scene["amount"]]]
        foot = [m2(scene["subtotal"]), m2(scene["gst"]), m2(scene["total"])]
        colw = [max([text_size(tmp, cols[j], fb)[0]] + [text_size(tmp, c, f)[0] for c in cells[j]] +
                    ([text_size(tmp, x, f)[0] for x in foot] if j == 3 else [])) + 28 for j in range(4)]
        colw[0] = max(colw[0], text_size(tmp, f"GST @ {scene['gst_rate']}%", fb)[0] + 28)
        rowh = int(fs * 2.0)
        x0, pad = 34, 34
        tw_ = sum(colw)
        W = max(tw_, text_size(tmp, scene["address"], f)[0], text_size(tmp, scene["vendor"], fh)[0]) + 2 * x0
        head_h = int(fs * 6.6)
        H = pad + head_h + rowh * (n + 1) + rowh * 3 + int(fs * 3.2) + pad
        img = Image.new("RGB", (W, H), th["bg"])
        d = ImageDraw.Draw(img)
        accent = (37, 99, 235) if scene["theme"] != "dark" else (60, 70, 110)
        y = pad
        d.text((x0, y), scene["vendor"], fill=th["fg"], font=fh)
        d.text((W - x0 - text_size(d, "TAX INVOICE", fb)[0], y + 4), "TAX INVOICE", fill=accent if scene["theme"] != "dark" else th["fg"], font=fb)
        y += int(fs * 2.1)
        d.text((x0, y), scene["address"], fill=th["axis"], font=f)
        y += int(fs * 1.6)
        d.text((x0, y), f"Invoice: {scene['invoice_no']}", fill=th["fg"], font=f)
        dt = f"Date: {scene['date']}"
        d.text((W - x0 - text_size(d, dt, f)[0], y), dt, fill=th["fg"], font=f)
        ty = pad + head_h
        d.rectangle([x0, ty, x0 + tw_, ty + rowh], fill=accent)
        xs = [x0]
        for w in colw:
            xs.append(xs[-1] + w)
        for j, c in enumerate(cols):
            cw = text_size(d, c, fb)[0]
            tx = xs[j] + 14 if j == 0 else xs[j + 1] - 14 - cw
            d.text((tx, ty + (rowh - fs) / 2 - 2), c, fill=(255, 255, 255), font=fb)
        zebra = tuple(int(c * 0.94 + 255 * 0.06) if scene["theme"] == "dark" else int(c * 0.955) for c in th["bg"])
        boxes = []
        for i in range(n):
            yy = ty + rowh * (i + 1)
            if scene["zebra"] and i % 2 == 1:
                d.rectangle([x0, yy, x0 + tw_, yy + rowh], fill=zebra)
            for j in range(4):
                txt = cells[j][i]
                cw = text_size(d, txt, f)[0]
                tx = xs[j] + 14 if j == 0 else xs[j + 1] - 14 - cw
                d.text((tx, yy + (rowh - fs) / 2 - 2), txt, fill=th["fg"], font=f)
                if j > 0:
                    boxes.append({"field": ["qty", "rate", "amount"][j - 1], "row": i, "box": [xs[j] + 4, yy + 2, xs[j + 1] - 4, yy + rowh - 2]})
        yb = ty + rowh * (n + 1)
        d.line([x0, yb, x0 + tw_, yb], fill=th["axis"], width=1)
        labels = ["Subtotal", f"GST @ {scene['gst_rate']}%", "TOTAL PAYABLE"]
        for k, (lab, val) in enumerate(zip(labels, foot)):
            yy = yb + rowh * k
            if k == 2:
                d.rectangle([xs[2], yy + 1, x0 + tw_, yy + rowh], fill=zebra)
            d.text((xs[2] - 14 - text_size(d, lab, fb)[0], yy + (rowh - fs) / 2 - 2), lab, fill=th["fg"], font=fb)
            cw = text_size(d, val, f)[0]
            d.text((xs[4] - 14 - cw, yy + (rowh - fs) / 2 - 2), val, fill=th["fg"], font=f)
            boxes.append({"field": ["subtotal", "gst", "total"][k], "row": -1, "box": [xs[3] + 4, yy + 2, xs[4] - 4, yy + rowh - 2]})
        d.rectangle([x0, ty, x0 + tw_, yb], outline=th["axis"], width=1)
        thanks = "Thank you for shopping with us!"
        d.text(((W - text_size(d, thanks, f)[0]) / 2, H - pad - fs), thanks, fill=th["axis"], font=f)
        img, deg = degrade(img, rng, difficulty)
        item_region = [x0 + 6, ty + rowh + 1, xs[1] - 6, yb - 1]
        return img, {"boxes": boxes, "item_region": item_region, "row_h": rowh, "degradation": deg}

    def questions(self, scene, rng, difficulty):
        items, qty, amount = scene["items"], scene["qty"], scene["amount"]
        n = len(items)
        qs = [Question("total_payable", "ocr_lookup", "What is the total amount payable on this invoice, in rupees?",
                       scene["total"], "float", tolerance=0.01),
              Question("item_count", "counting", "How many different line items are listed on this invoice?", n, "int")]
        i = int(rng.integers(0, n))
        qs.append(Question("qty_lookup", "ocr_lookup", f"How many units of '{items[i]}' were bought?", qty[i], "int",
                           params={"row": i}))
        srt = sorted(amount)
        if core.NAIVE or srt[-1] - srt[-2] >= 1.0:
            qs.append(Question("max_amount", "comparison", "Which item has the highest line amount on this invoice?",
                               items[int(np.argmax(amount))], "choice", choices=list(items)))
        if difficulty >= 2:
            qs.append(Question("total_qty", "reasoning", "What is the total number of units bought across all line items?",
                               int(sum(qty)), "int"))
            ok = scene["error"] is None
            qs.append(Question("audit", "reasoning",
                               "Check this invoice: is every line amount equal to quantity x rate, and is the total equal to "
                               "subtotal + GST?", "yes" if ok else "no", "yesno"))
        return qs

    # ------------------------------------------------------------------ verification
    def _read(self, img, scene, meta):
        arr = np.asarray(img).astype(np.int32)
        bg = np.array(THEMES[scene["theme"]]["bg"])
        fg = np.array(THEMES[scene["theme"]]["fg"])
        axis = (fg - bg).astype(np.float32)
        ink_full = np.clip(((arr - bg) * axis).sum(-1) / float((axis ** 2).sum()), 0, 1)
        ocr = GlyphOCR(scene["font_size"])
        vals, wrong = {}, []
        for b in meta["boxes"]:
            x0, y0, x1, y1 = b["box"]
            txt = ocr.read(ink_full[y0:y1, x0:x1])
            fld, r = b["field"], b["row"]
            truth = str(scene["qty"][r]) if fld == "qty" else m2(scene[fld][r] if r >= 0 else scene[fld])
            if txt != truth:
                wrong.append(f"{fld}[{r}]: ocr '{txt}' vs '{truth}'")
            try:
                vals[(fld, r)] = float(txt)
            except ValueError:
                pass
        # count line items from the ink profile of the item column (independent of the OCR boxes)
        x0, y0, x1, y1 = meta["item_region"]
        prof = (ink_full[y0:y1, x0:x1] > 0.45).sum(1) > 1
        runs, inrun, gap = 0, False, 0
        for v in prof:
            if v and not inrun:
                runs += 1
                inrun = True
                gap = 0
            elif not v:
                gap += 1
                if gap > 2:
                    inrun = False
        return vals, wrong, runs

    def verify(self, img, scene, meta, questions):
        vals, wrong, runs = self._read(img, scene, meta)
        n = len(scene["items"])
        checks = [Check("pixel_ocr_readback", not wrong, f"{len(meta['boxes']) - len(wrong)}/{len(meta['boxes'])} printed numbers read back"
                        + ("; " + "; ".join(wrong[:3]) if wrong else "")),
                  Check("pixel_line_item_count", runs == n, f"{runs} text rows found in item column (truth {n})")]
        if wrong:
            return checks
        q_ = [vals[("qty", i)] for i in range(n)]
        r_ = [vals[("rate", i)] for i in range(n)]
        a_ = [vals[("amount", i)] for i in range(n)]
        sub, gst, tot = vals[("subtotal", -1)], vals[("gst", -1)], vals[("total", -1)]
        consistent = (all(abs(q * r - a) < 0.005 for q, r, a in zip(q_, r_, a_)) and abs(sum(a_) - sub) < 0.005
                      and abs(round(sub * scene["gst_rate"] / 100, 2) - gst) < 0.005 and abs(sub + gst - tot) < 0.005)
        bad = []
        for q in questions:
            got = {
                "total_payable": tot,
                "item_count": runs,
                "qty_lookup": int(q_[q.params.get("row", 0)]),
                "max_amount": scene["items"][int(np.argmax(a_))],
                "total_qty": int(sum(q_)),
                "audit": "yes" if consistent else "no",
            }.get(q.template, q.answer)
            if (isinstance(got, float) and abs(got - float(q.answer)) > 0.005) or (not isinstance(got, float) and got != q.answer):
                bad.append(f"{q.template}: pixels say {got}, truth {q.answer}")
            if q.template == "max_amount" and sorted(a_)[-1] - sorted(a_)[-2] < 1.0:
                bad.append("max_amount: ambiguous, top two line amounts differ by < 1.00")
        checks.append(Check("answers_rederived_from_pixels", not bad,
                            ("; ".join(bad) or "all answers match") + f" (arithmetic {'consistent' if consistent else 'INCONSISTENT'} per OCR)"))
        return checks
