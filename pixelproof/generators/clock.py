"""Analog clocks: a famously hard visual skill for multimodal models (hand discrimination + angle)."""
from __future__ import annotations

import math

import numpy as np

from .. import core
from ..core import Check, Generator, Question, Reject, register
from ..render import THEMES, degrade, finish, font, supersample, text_size

ROMAN = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
FACES = [(255, 255, 255), (252, 248, 235), (240, 245, 255)]
HANDS = [(25, 25, 25), (20, 30, 60), (45, 25, 20)]


def fmt_time(h, m):
    return f"{h}:{m:02d}"


@register
class ClockGenerator(Generator):
    family = "clock"
    description = "Analog clock faces probing time reading, hour/minute hand discrimination."

    def sample(self, rng, difficulty):
        h = int(rng.integers(1, 13))
        m = int(rng.integers(0, 12)) * 5 if difficulty == 1 else int(rng.integers(0, 60))
        ha = (h % 12) * 30 + m * 0.5
        ma = m * 6
        sep = abs((ha - ma + 180) % 360 - 180)
        if sep < 16 and not core.NAIVE:
            raise Reject("hands overlap")
        numerals = "arabic" if difficulty == 1 else ("arabic" if difficulty == 2 else str(rng.choice(["roman", "none"])))
        second = None
        if difficulty == 3:
            sa = float(rng.uniform(0, 360))
            if min(abs((sa - ha + 180) % 360 - 180), abs((sa - ma + 180) % 360 - 180)) < 12 and not core.NAIVE:
                raise Reject("second hand overlaps")
            second = round(sa, 1)
        bgs = ["light", "paper", "dark"]
        return {"h": h, "m": m, "numerals": numerals, "second_angle": second,
                "theme": "light" if difficulty == 1 else bgs[int(rng.integers(0, 3))],
                "face": FACES[int(rng.integers(0, 3))], "hand": HANDS[int(rng.integers(0, 3))], "W": 520, "H": 520}

    def render(self, scene, rng, difficulty):
        W, H = scene["W"], scene["H"]
        th = THEMES[scene["theme"]]
        img, d, s = supersample(W, H, th["bg"])
        cx, cy, R = 260, 260, 210
        d.ellipse([(cx - R - 12) * s, (cy - R - 12) * s, (cx + R + 12) * s, (cy + R + 12) * s], fill=(70, 70, 78))
        d.ellipse([(cx - R) * s, (cy - R) * s, (cx + R) * s, (cy + R) * s], fill=tuple(scene["face"]))
        for k in range(60):
            a = math.radians(k * 6)
            r0 = R * (0.86 if k % 5 == 0 else 0.92)
            w = 4 if k % 5 == 0 else 2
            d.line([((cx + r0 * math.sin(a)) * s, (cy - r0 * math.cos(a)) * s),
                    ((cx + R * 0.97 * math.sin(a)) * s, (cy - R * 0.97 * math.cos(a)) * s)], fill=(60, 60, 60), width=w * s)
        if scene["numerals"] != "none":
            f = font(int(R * (0.15 if scene["numerals"] == "arabic" else 0.12)) * s, serif=scene["numerals"] == "roman")
            for k in range(12):
                lab = str(12 if k == 0 else k) if scene["numerals"] == "arabic" else ROMAN[k]
                a = math.radians(k * 30)
                tw, tht = text_size(d, lab, f)
                px, py = cx + R * 0.74 * math.sin(a), cy - R * 0.74 * math.cos(a)
                d.text((px * s - tw / 2, py * s - tht / 2 - 4 * s), lab, fill=(40, 40, 40), font=f)

        def hand(angle, length, width, col):
            a = math.radians(angle)
            d.line([((cx - 0.08 * R * math.sin(a)) * s, (cy + 0.08 * R * math.cos(a)) * s),
                    ((cx + length * R * math.sin(a)) * s, (cy - length * R * math.cos(a)) * s)], fill=col, width=int(width * s))

        h, m = scene["h"], scene["m"]
        hand((h % 12) * 30 + m * 0.5, 0.50, 11, tuple(scene["hand"]))
        hand(m * 6, 0.80, 6, tuple(scene["hand"]))
        if scene["second_angle"] is not None:
            hand(scene["second_angle"], 0.84, 2, (220, 38, 38))
        d.ellipse([(cx - 9) * s, (cy - 9) * s, (cx + 9) * s, (cy + 9) * s], fill=tuple(scene["hand"]))
        img = finish(img, W, H)
        img, deg = degrade(img, rng, difficulty)
        return img, {"center": (cx, cy), "radius": R, "degradation": deg}

    def questions(self, scene, rng, difficulty):
        h, m = scene["h"], scene["m"]
        tol = {1: 0, 2: 1, 3: 2}[difficulty]
        qs = [Question("read_time", "temporal", "What time is shown on this analog clock?", fmt_time(h, m), "time", tolerance=tol),
              Question("minutes_past", "temporal", "How many minutes past the hour does the clock show?", m, "int",
                       tolerance=tol)]
        if 4 <= m <= 55:
            qs.append(Question("hour_hand", "temporal",
                               "Which hour number (1-12) has the short hour hand most recently passed?", h, "int"))
        return qs

    def verify(self, img, scene, meta, questions):
        arr = np.asarray(img).astype(np.int32)
        (cx, cy), R = meta["center"], meta["radius"]
        dark = (arr.max(-1) < 95) & ((arr.max(-1) - arr.min(-1)) < 60)   # hand ink: dark & unsaturated

        def profile(r0, r1):
            prof = np.zeros(720)
            rs = np.linspace(r0 * R, r1 * R, 40)
            for k in range(720):
                a = math.radians(k / 2)
                xs = np.clip((cx + rs * math.sin(a)).round().astype(int), 0, arr.shape[1] - 1)
                ys = np.clip((cy - rs * math.cos(a)).round().astype(int), 0, arr.shape[0] - 1)
                prof[k] = dark[ys, xs].mean()
            return prof

        def peak(prof):
            # centre of mass of the strongest contiguous run (sub-degree precision)
            best = prof.max()
            idx = np.where(prof >= best * 0.85)[0]
            k0 = int(np.argmax(prof))
            run = [k for k in idx if abs((k - k0 + 360) % 720 - 360) <= 12]
            ang = np.angle(np.mean([np.exp(1j * math.radians(k / 2)) for k in run]), deg=True) % 360
            return ang

        mprof = profile(0.58, 0.70)
        ma = peak(mprof)
        hprof = profile(0.22, 0.44)
        for k in range(720):                     # suppress the minute hand in the hour band
            if abs((k / 2 - ma + 180) % 360 - 180) < 9:
                hprof[k] = 0
        ha = peak(hprof)
        pm = int(round(ma / 6)) % 60
        ph = int(math.floor(((ha - pm * 0.5) % 360) / 30 + 0.5)) % 12 or 12
        h, m = scene["h"], scene["m"]
        dm = abs((pm - m + 30) % 60 - 30)
        checks = [Check("pixel_minute_hand_angle", dm <= 1, f"minute hand at {ma:.1f}° -> {pm} min (truth {m})"),
                  Check("pixel_hour_hand_angle", ph == h, f"hour hand at {ha:.1f}° -> hour {ph} (truth {h})"),
                  Check("pixel_hands_separable", abs((ha - ma + 180) % 360 - 180) >= 12,
                        f"measured hands {abs((ha - ma + 180) % 360 - 180):.1f}° apart (need >= 12° to be unambiguous)")]
        bad = []
        for q in questions:
            if q.template == "hour_hand" and ph != q.answer:
                bad.append(f"hour_hand: pixels say {ph}")
        checks.append(Check("answers_rederived_from_pixels", not bad, "; ".join(bad) or "all answers match"))
        return checks
