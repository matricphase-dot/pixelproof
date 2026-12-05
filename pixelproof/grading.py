"""Robust answer extraction + type-aware grading.

Models rarely answer in a perfectly clean format ("There are 5 red circles.", "3:07 PM",
"**Mango**"). The grader extracts the answer deterministically and records *why* a response
was judged wrong (wrong value vs. unparseable), which matters for fair evaluation.
"""
from __future__ import annotations

import re

WORD_NUM = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split())}
NUM_RE = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")


def _clean(text: str) -> str:
    t = str(text or "").strip()
    t = re.sub(r"<think>.*?</think>", " ", t, flags=re.S | re.I)        # reasoning traces
    m = re.search(r"(?:final answer|answer)\s*[:\-]\s*(.+)", t, flags=re.I | re.S)
    if m:
        t = m.group(1)
    return t.replace("*", "").replace("`", "").strip()


def extract_number(text: str):
    t = _clean(text)
    m = NUM_RE.search(t)
    if m:
        return float(m.group(0).replace(",", ""))
    for w in re.findall(r"[a-z]+", t.lower()):
        if w in WORD_NUM:
            return float(WORD_NUM[w])
    return None


def extract_time(text: str):
    t = _clean(text).lower()
    m = re.search(r"(\d{1,2})\s*[:.h]\s*(\d{2})", t)
    if m:
        return int(m.group(1)) % 12, int(m.group(2))
    m = re.search(r"(\d{1,2})\s*o'?\s*clock", t)
    if m:
        return int(m.group(1)) % 12, 0
    words = {"quarter past": 15, "half past": 30, "quarter to": -15}
    for k, v in words.items():
        m = re.search(k + r"\s+(\d{1,2}|\w+)", t)
        if m:
            h = m.group(1)
            h = int(h) if h.isdigit() else WORD_NUM.get(h)
            if h is not None:
                return ((h - 1) % 12, 45) if v < 0 else (h % 12, v)
    return None


def extract_choice(text: str, choices, aliases=None):
    t = _clean(text).lower().strip().strip(".!")
    canon = {str(c).lower(): c for c in choices}
    for a, c in (aliases or {}).items():
        canon.setdefault(a.lower(), c)
    if t in canon:
        return canon[t]
    hits = []
    for key, c in canon.items():
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", t):
            hits.append((m.start(), c))
    distinct = {c for _, c in hits}
    if len(distinct) == 1:
        return distinct.pop()
    if hits:  # several candidates mentioned -> take the first one (models usually lead with the answer)
        return sorted(hits)[0][1]
    return None


def grade(question: dict, response: str) -> dict:
    """Return {'correct': bool, 'parsed': ..., 'status': 'ok'|'wrong'|'unparseable'}."""
    at = question["answer_type"]
    gt = question["answer"]
    tol = float(question.get("tolerance") or 0)
    if at in ("int", "float"):
        v = extract_number(response)
        if v is None:
            return {"correct": False, "parsed": None, "status": "unparseable"}
        ok = abs(v - float(gt)) <= (tol if at == "float" else max(tol, 0) + 1e-9)
        return {"correct": bool(ok), "parsed": v, "status": "ok" if ok else "wrong",
                "abs_error": round(abs(v - float(gt)), 4)}
    if at == "time":
        p = extract_time(response)
        if p is None:
            return {"correct": False, "parsed": None, "status": "unparseable"}
        gh, gm = map(int, str(gt).split(":"))
        diff = abs(((p[0] * 60 + p[1]) - ((gh % 12) * 60 + gm) + 360) % 720 - 360)
        ok = diff <= tol
        return {"correct": bool(ok), "parsed": f"{p[0] or 12}:{p[1]:02d}", "status": "ok" if ok else "wrong",
                "abs_error": diff}
    if at == "yesno":
        t = _clean(response).lower()
        m = re.search(r"\b(yes|no)\b", t)
        if not m:
            return {"correct": False, "parsed": None, "status": "unparseable"}
        ok = m.group(1) == str(gt).lower()
        return {"correct": ok, "parsed": m.group(1), "status": "ok" if ok else "wrong"}
    if at == "choice":
        c = extract_choice(response, question.get("choices") or [], question.get("aliases"))
        if c is None:
            return {"correct": False, "parsed": None, "status": "unparseable"}
        ok = str(c).lower() == str(gt).lower()
        return {"correct": ok, "parsed": c, "status": "ok" if ok else "wrong"}
    raise ValueError(at)
