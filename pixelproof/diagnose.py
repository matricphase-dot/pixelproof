"""Error taxonomy: explain *why* a model is wrong, not only *how often*.

Because every task has structured, verified truth, wrong answers can be classified automatically:
  clock      hand swap (read hour hand as minutes and vice versa) · hour off-by-one · minute error
  counting   under-count vs over-count, signed error as a function of the true count
  existence  hallucination (says "yes" to absent objects) vs miss
  choice     first-option bias among wrong answers · answered outside the allowed options
  values     near miss (within 2x tolerance) vs gross error; relative error
  format     unparseable responses
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict

from .evaluate import load_runs
from .grading import extract_time


def _qindex(bench_dir):
    out = {}
    with open(os.path.join(bench_dir, "questions.jsonl")) as fh:
        for line in fh:
            q = json.loads(line)
            out[q["qid"]] = q
    return out


def diagnose(bench_dir: str) -> dict:
    qi = _qindex(bench_dir)
    result = {}
    for model, run in load_runs(bench_dir).items():
        clock = Counter()
        count_signed = defaultdict(list)
        exist = Counter()
        choice = Counter()
        values = Counter()
        audit = Counter()
        rel_err = []
        n_unparse = 0
        for r in run["records"]:
            q = qi.get(r["qid"])
            if not q:
                continue
            if r["status"] == "unparseable":
                n_unparse += 1
            if q["answer_type"] == "time":
                if r["correct"]:
                    clock["correct"] += 1
                    continue
                p = extract_time(r["response"] or "")
                if not p:
                    clock["unparseable"] += 1
                    continue
                gh, gm = map(int, q["answer"].split(":"))
                ph, pm = p
                gh12 = gh % 12
                if abs(pm - (gh12 * 5) % 60) <= 3 and (ph % 12) == (round(gm / 5) % 12):
                    clock["hand_swap"] += 1
                elif abs(((pm - gm + 30) % 60) - 30) <= max(2, int(q.get("tolerance") or 0)) and ph % 12 != gh12:
                    clock["hour_wrong_minute_right"] += 1
                elif ph % 12 == gh12:
                    clock["minute_wrong_hour_right"] += 1
                else:
                    clock["both_wrong"] += 1
            elif q["skill"] == "counting" and q["answer_type"] == "int":
                if r.get("parsed") is not None:
                    count_signed[int(q["answer"])].append(float(r["parsed"]) - float(q["answer"]))
            if q["template"] == "audit":
                if q["answer"] == "no":
                    audit["bad_total"] += 1
                    audit["bad_approved"] += r.get("parsed") == "yes"
                else:
                    audit["good_total"] += 1
                    audit["good_flagged"] += r.get("parsed") == "no"
            if q["template"] in ("exists",):
                if q["answer"] == "no":
                    exist["absent_total"] += 1
                    exist["hallucinated_yes"] += r.get("parsed") == "yes"
                else:
                    exist["present_total"] += 1
                    exist["missed"] += r.get("parsed") == "no"
            if q["answer_type"] == "choice" and q.get("choices") and len(q["choices"]) > 2:
                choice["total"] += 1
                if not r["correct"]:
                    choice["wrong"] += 1
                    if r.get("parsed") is None:
                        choice["outside_options"] += 1
                    elif str(r["parsed"]) == str(q["choices"][0]):
                        choice["picked_first_option"] += 1
            if q["answer_type"] == "float" and q["skill"] in ("value_reading", "reasoning"):
                if r.get("parsed") is None:
                    continue
                err = abs(float(r["parsed"]) - float(q["answer"]))
                tol = float(q.get("tolerance") or 0.5)
                values["total"] += 1
                if err <= tol:
                    values["within_tolerance"] += 1
                elif err <= 2 * tol:
                    values["near_miss"] += 1
                else:
                    values["gross_error"] += 1
                if float(q["answer"]) != 0:
                    rel_err.append(err / abs(float(q["answer"])))
        under = sum(1 for v in count_signed.values() for e in v if e < 0)
        over = sum(1 for v in count_signed.values() for e in v if e > 0)
        exact = sum(1 for v in count_signed.values() for e in v if e == 0)
        bins = {"0-2": (0, 2), "3-5": (3, 5), "6-9": (6, 9), "10+": (10, 999)}
        by_bin = {}
        for name, (lo, hi) in bins.items():
            errs = [e for k, v in count_signed.items() if lo <= k <= hi for e in v]
            if errs:
                by_bin[name] = {"n": len(errs), "exact": sum(e == 0 for e in errs) / len(errs),
                                "mean_signed_error": sum(errs) / len(errs)}
        rel_err.sort()
        result[model] = {
            "kind": run["meta"].get("kind"),
            "clock": dict(clock),
            "counting": {"exact": exact, "under": under, "over": over, "by_true_count": by_bin},
            "existence": {**exist, "hallucination_rate": exist["hallucinated_yes"] / exist["absent_total"] if exist["absent_total"] else None,
                          "miss_rate": exist["missed"] / exist["present_total"] if exist["present_total"] else None},
            "choice": {**choice, "first_option_share_of_wrong": choice["picked_first_option"] / choice["wrong"] if choice["wrong"] else None,
                       "chance_first_option": None},
            "values": {**values, "median_relative_error": rel_err[len(rel_err) // 2] if rel_err else None},
            "audit": {**audit, "approval_of_wrong_bills": audit["bad_approved"] / audit["bad_total"] if audit["bad_total"] else None,
                      "false_alarm_rate": audit["good_flagged"] / audit["good_total"] if audit["good_total"] else None},
            "unparseable": n_unparse,
        }
    with open(os.path.join(bench_dir, "diagnosis.json"), "w") as fh:
        json.dump(result, fh, indent=2)
    return result
