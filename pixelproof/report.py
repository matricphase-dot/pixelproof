"""Self-contained HTML dashboard (inline CSS/SVG, base64 thumbnails; opens offline)."""
from __future__ import annotations

import base64
import html
import io
import json
import os
from collections import defaultdict

from PIL import Image

from .core import DIFFICULTY_NAMES, SKILLS
from .evaluate import load_runs, summarize
from .factory import load_tasks

KIND_BADGE = {"api": ("REAL MODEL", "#16a34a"), "baseline": ("BASELINE", "#64748b"), "simulated": ("SIMULATED", "#d97706")}
FAMILY_TITLES = {"bars": "Bar charts", "lines": "Line charts", "pie": "Pie charts", "shapes": "Shape scenes",
                 "table": "Tables (OCR)", "clock": "Analog clocks",
                 "receipt": "GST invoices"}



def _pct_or_dash(x):
    return "–" if x is None else f"{100 * x:.1f}%"

def esc(x) -> str:
    return html.escape(str(x))


def thumb(path: str, width: int = 380) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((width, width))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def heat(v: float | None) -> str:
    if v is None:
        return "background:#f1f5f9;color:#94a3b8"
    # red (0) -> amber (0.5) -> green (1)
    if v < 0.5:
        r, g, b = 239, int(68 + (158 - 68) * v * 2), 68
    else:
        t = (v - 0.5) * 2
        r, g, b = int(239 - (239 - 34) * t), int(158 + (197 - 158) * t), int(68 + (94 - 68) * t)
    return f"background:rgba({r},{g},{b},0.22);color:#0f172a"


def pct(v) -> str:
    return "–" if v is None else f"{100 * v:.0f}%"


def difficulty_svg(summaries: dict) -> str:
    W, H, pad = 560, 260, 44
    colors = ["#2563eb", "#dc2626", "#16a34a", "#d97706", "#7c3aed", "#0891b2", "#db2777", "#475569"]
    out = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px">']
    for k in range(0, 101, 25):
        y = H - pad - (H - 2 * pad) * k / 100
        out.append(f'<line x1="{pad}" x2="{W - 20}" y1="{y}" y2="{y}" stroke="#e2e8f0"/>'
                   f'<text x="{pad - 8}" y="{y + 4}" font-size="11" text-anchor="end" fill="#64748b">{k}%</text>')
    xs = {d: pad + 30 + (W - pad - 80) * (d - 1) / 2 for d in (1, 2, 3)}
    for d, x in xs.items():
        out.append(f'<text x="{x}" y="{H - pad + 20}" font-size="12" text-anchor="middle" fill="#334155">{DIFFICULTY_NAMES[d]}</text>')
    ly = 16
    for i, (name, s) in enumerate(summaries.items()):
        c = colors[i % len(colors)]
        pts = [(xs[int(d)], H - pad - (H - 2 * pad) * v["acc"]) for d, v in s["by_difficulty"].items()]
        out.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.5" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
        for x, y in pts:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{c}"/>')
        out.append(f'<rect x="{W - 170}" y="{ly - 9 + H - 2 * pad - 40}" width="12" height="4" fill="{c}"/><text x="{W - 152}" y="{ly - 4 + H - 2 * pad - 40}" font-size="11" fill="#334155">{esc(name)}</text>')
        ly += 16
    out.append("</svg>")
    return "".join(out)


def build_report(bench_dir: str, out: str | None = None, probe_dir: str | None = None) -> str:
    out = out or os.path.join(bench_dir, "report.html")
    if probe_dir is None:
        cand = os.path.join(os.path.dirname(os.path.abspath(bench_dir)), "probes")
        probe_dir = cand if os.path.exists(os.path.join(cand, "questions.jsonl")) else None
    from .diagnose import diagnose
    diag = diagnose(bench_dir)
    probes = None
    if probe_dir:
        from .probes import analyze_probes
        probes = analyze_probes(probe_dir)
    manifest = json.load(open(os.path.join(bench_dir, "manifest.json")))
    audit = json.load(open(os.path.join(bench_dir, "audit.json"))) if os.path.exists(os.path.join(bench_dir, "audit.json")) else None
    tasks = load_tasks(bench_dir)
    task_by_id = {t["task_id"]: t for t in tasks}
    runs = load_runs(bench_dir)
    order = sorted(runs, key=lambda n: ({"api": 0, "simulated": 1, "baseline": 2}[runs[n]["meta"].get("kind", "api")], n))
    sums = {n: summarize(runs[n]["records"]) for n in order}
    families = manifest["families"]
    skills = sorted({r["skill"] for n in runs for r in runs[n]["records"]})
    any_sim = any(runs[n]["meta"].get("kind") == "simulated" for n in runs)
    any_real = any(runs[n]["meta"].get("kind") == "api" for n in runs)

    css = """
    *{box-sizing:border-box} body{margin:0;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;background:#f8fafc;color:#0f172a}
    header{background:linear-gradient(120deg,#0f172a,#1e3a8a 60%,#2563eb);color:#fff;padding:36px 40px 28px}
    header h1{margin:0;font-size:30px;letter-spacing:-.5px} header p{margin:6px 0 0;color:#cbd5e1;max-width:900px}
    main{max-width:1240px;margin:0 auto;padding:24px 28px 60px}
    .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:-46px 0 22px}
    .card{background:#fff;border-radius:12px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.08),0 6px 20px rgba(15,23,42,.06)}
    .card b{display:block;font-size:24px;letter-spacing:-.5px} .card span{font-size:12px;color:#64748b;text-transform:uppercase;letter-spacing:.4px}
    section{background:#fff;border-radius:14px;padding:22px 24px;margin:18px 0;box-shadow:0 1px 3px rgba(0,0,0,.06)}
    h2{margin:0 0 4px;font-size:20px} .sub{color:#64748b;margin:0 0 14px;font-size:14px}
    table{border-collapse:collapse;width:100%;font-size:13.5px} th,td{padding:8px 10px;border-bottom:1px solid #eef2f7;text-align:center}
    th{background:#f8fafc;font-weight:600;color:#334155} td:first-child,th:first-child{text-align:left}
    .badge{display:inline-block;font-size:10px;font-weight:700;padding:2px 7px;border-radius:999px;color:#fff;margin-left:6px;vertical-align:middle}
    .warn{background:#fffbeb;border:1px solid #fcd34d;color:#78350f;padding:10px 14px;border-radius:10px;font-size:13.5px;margin:10px 0}
    .ok{color:#15803d;font-weight:600} .bad{color:#b91c1c;font-weight:600}
    .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:16px}
    .task{border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;background:#fff}
    .task img{width:100%;display:block;background:#f1f5f9;border-bottom:1px solid #e2e8f0}
    .task .body{padding:10px 12px;font-size:12.5px} .task .tag{font-size:11px;color:#475569;font-weight:600;text-transform:uppercase;letter-spacing:.4px}
    .q{margin:6px 0;padding-left:8px;border-left:3px solid #cbd5e1} .q .a{color:#1d4ed8;font-weight:600}
    .chk{font-size:11.5px;color:#475569;margin-top:6px}
    .pipe{display:flex;flex-wrap:wrap;gap:8px;align-items:stretch}
    .step{flex:1 1 150px;background:#f1f5f9;border-radius:10px;padding:10px 12px;font-size:12.5px;position:relative}
    .step b{display:block;font-size:13.5px;margin-bottom:2px;color:#1e3a8a}
    .two{display:grid;grid-template-columns:1fr 1fr;gap:18px} @media(max-width:900px){.two{grid-template-columns:1fr}}
    .bar{height:10px;background:#e2e8f0;border-radius:5px;overflow:hidden} .bar i{display:block;height:100%;background:#2563eb}
    code{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:12.5px}
    footer{color:#94a3b8;text-align:center;font-size:12px;margin-top:30px}
    """
    h = [f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>PixelProof report</title><style>{css}</style></head><body>"]
    h.append("<header><h1>PixelProof · Visual Task Factory report</h1>"
             "<p>Synthetic visual tasks with <b>pixel-verified ground truth</b>. Every image is generated from a seeded scene spec, every answer is "
             "computed from that spec, and then <b>independently re-derived from the rendered pixels</b> before the task is accepted.</p></header><main>")

    ver = audit["verification"] if audit else {}
    rep = audit["reproducibility"] if audit else {}
    cards = [(manifest["n_tasks"], "verified images"), (manifest["n_questions"], "questions"), (len(families), "task families"),
             (len({q for t in tasks for q in [x['template'] for x in t['questions']]}), "question templates"),
             (f"{100 * ver.get('acceptance_rate', 0):.0f}%", "pass verification"),
             (f"{rep.get('identical', 0)}/{rep.get('checked', 0)}", "bit-exact regenerations")]
    if audit and "mutation_testing" in audit:
        mt = audit["mutation_testing"]
        cards.append((f"{mt['detected']}/{mt['injected']}", "injected label errors caught"))
    h.append("<div class='cards'>" + "".join(f"<div class='card'><b>{esc(v)}</b><span>{esc(k)}</span></div>" for v, k in cards) + "</div>")

    # key findings (auto-generated from real-model data)
    real = [n for n in order if runs[n]["meta"].get("kind") == "api"]
    if real:
        h.append(key_findings(real, sums, diag, probes))

    # pipeline
    h.append("<section><h2>How the factory works</h2><p class='sub'>Deterministic, self-checking, reproducible. One seed always gives the same bytes.</p><div class='pipe'>"
             "<div class='step'><b>1 · Sample scene</b>seeded RNG → scene spec (values, objects, style, difficulty knobs)</div>"
             "<div class='step'><b>2 · Ambiguity guards</b>reject ties, near-equal values, occlusion, overlapping hands/labels</div>"
             "<div class='step'><b>3 · Render</b>anti-aliased drawing, themes, hard-mode noise / blur / JPEG</div>"
             "<div class='step'><b>4 · Ask</b>templated questions; truth computed from the spec</div>"
             "<div class='step'><b>5 · Verify from pixels</b>colour masks, contour classifier, bar/line read-back, pie area, glyph OCR, clock-hand angles</div>"
             "<div class='step'><b>6 · Accept or resample</b>only tasks whose pixel evidence re-derives every answer are kept</div>"
             "<div class='step'><b>7 · Evaluate</b>any VLM → tolerant answer parsing → per-skill / per-difficulty diagnostics</div></div></section>")

    # leaderboard
    if sums:
        h.append("<section><h2>Leaderboard</h2><p class='sub'>Accuracy with 95% Wilson confidence interval; per-family breakdown.</p>")
        if any_sim:
            h.append("<div class='warn'><b>Note:</b> rows tagged <b>SIMULATED</b> are offline stand-ins whose errors follow failure modes reported in the "
                     "multimodal-evaluation literature. They exist so the pipeline and dashboard can be demonstrated without API keys. "
                     "They are <b>not real model measurements</b>. Rows tagged <b>REAL MODEL</b> are actual API results.</div>")
        h.append("<table><tr><th>Model</th><th>Overall</th><th>95% CI</th><th>n</th>" + "".join(f"<th>{esc(FAMILY_TITLES.get(f, f))}</th>" for f in families) + "<th>Unparseable</th></tr>")
        for n in order:
            s = sums[n]
            lab, col = KIND_BADGE.get(runs[n]["meta"].get("kind", "api"), ("", "#000"))
            h.append(f"<tr><td><b>{esc(n)}</b><span class='badge' style='background:{col}'>{lab}</span></td>"
                     f"<td style='{heat(s['acc'])}'><b>{pct(s['acc'])}</b></td><td>{pct(s['ci'][0])}–{pct(s['ci'][1])}</td><td>{s['n']}</td>"
                     + "".join(f"<td style='{heat(s['by_family'].get(f, {}).get('acc'))}'>{pct(s['by_family'].get(f, {}).get('acc'))}</td>" for f in families)
                     + f"<td>{s['unparseable']}</td></tr>")
        h.append("</table></section>")

        # skills + difficulty
        h.append("<section class='two'><div><h2>Skill profile</h2><p class='sub'>Which visual abilities break first.</p><table><tr><th>Skill</th>"
                 + "".join(f"<th>{esc(n)}</th>" for n in order) + "</tr>")
        for sk in skills:
            h.append(f"<tr><td title='{esc(SKILLS.get(sk, ''))}'>{esc(sk.replace('_', ' '))}</td>"
                     + "".join(f"<td style='{heat(sums[n]['by_skill'].get(sk, {}).get('acc'))}'>{pct(sums[n]['by_skill'].get(sk, {}).get('acc'))}</td>" for n in order) + "</tr>")
        h.append("</table></div><div><h2>Difficulty curve</h2><p class='sub'>A working difficulty knob should make accuracy fall monotonically.</p>"
                 + difficulty_svg({n: sums[n] for n in order if runs[n]["meta"].get("kind") != "baseline" or n == "random"}) + "</div></section>")

        # hardest templates for the most interesting model
        focus = next((n for n in order if runs[n]["meta"].get("kind") == "api"), None) or next((n for n in order if runs[n]["meta"].get("kind") == "simulated"), order[0])
        tm = sorted(sums[focus]["by_template"].items(), key=lambda kv: kv[1]["acc"])[:15]
        h.append(f"<section><h2>Where <i>{esc(focus)}</i> struggles</h2><p class='sub'>Accuracy per question template (n = questions), hardest 15 first.</p><table>"
                 "<tr><th>Template</th><th style='width:45%'>Accuracy</th><th>n</th></tr>")
        for k, v in tm:
            h.append(f"<tr><td><code>{esc(k)}</code></td><td><div class='bar'><i style='width:{100 * v['acc']:.0f}%;background:{'#dc2626' if v['acc'] < .5 else '#d97706' if v['acc'] < .8 else '#16a34a'}'></i></div>"
                     f"<div style='font-size:11px;text-align:right'>{pct(v['acc'])}</div></td><td>{v['n']}</td></tr>")
        h.append("</table></section>")

    # quality audit
    if audit:
        v = audit["visual"]
        b = audit["bias"]
        h.append("<section class='two'><div><h2>Validation &amp; reproducibility</h2><p class='sub'>Every accepted task passed all of its pixel checks.</p><table>")
        h.append(f"<tr><td>Generation attempts → accepted</td><td>{ver['total_generation_attempts']} → {ver['accepted']} ({100 * ver['acceptance_rate']:.1f}%)</td></tr>")
        for r, c in ver["rejections_by_reason"].items():
            h.append(f"<tr><td>Rejected: {esc(r.replace('_', ' '))}</td><td>{c}</td></tr>")
        h.append(f"<tr><td>Regenerated from seed, byte-identical</td><td class='{'ok' if rep['identical'] == rep['checked'] else 'bad'}'>{rep['identical']}/{rep['checked']}</td></tr>")
        if "mutation_testing" in audit:
            mt = audit["mutation_testing"]
            h.append(f"<tr><td><b>Mutation test</b>: label errors injected → caught by pixel verifiers</td><td class='{'ok' if mt['detection_rate'] == 1 else 'bad'}'>"
                     f"{mt['detected']}/{mt['injected']} ({100 * mt['detection_rate']:.0f}%)</td></tr>")
            ex, fams_seen = [], set()
            for e in mt["examples"]:
                if e["detected"] and e["family"] not in fams_seen:
                    fams_seen.add(e["family"])
                    ex.append(e)
            for e in ex:
                h.append(f"<tr><td style='color:#64748b;font-size:12px'>&nbsp;&nbsp;e.g. {esc(e['family'])}: {esc(e['mutation'])}</td>"
                         f"<td style='font-size:12px'>caught by <code>{esc(e['failed_checks'][0])}</code></td></tr>")
        h.append(f"<tr><td>Dataset fingerprint (SHA-256)</td><td><code>{manifest['dataset_sha256'][:24]}…</code></td></tr>")
        for name, c in sorted(ver["checks_passed_on_accepted"].items()):
            h.append(f"<tr><td>check <code>{esc(name)}</code></td><td class='ok'>passed on {c} tasks</td></tr>")
        h.append("</table></div><div><h2>Meaningful variation</h2><p class='sub'>Visual and semantic diversity, and absence of answer shortcuts.</p><table>")
        h.append(f"<tr><td>Unique scene specs</td><td>{v['unique_scene_specs']}/{audit['n_tasks']}</td></tr>")
        h.append(f"<tr><td>Exact duplicate images</td><td class='{'ok' if v['exact_duplicate_images'] == 0 else 'bad'}'>{v['exact_duplicate_images']}</td></tr>")
        h.append(f"<tr><td>Near-duplicate pairs ({esc(v['near_duplicate_rule'])})</td><td>{v['near_duplicate_pairs']} of {v['pairs_compared']:,}</td></tr>")
        for f, x in v["per_family"].items():
            h.append(f"<tr><td>{esc(FAMILY_TITLES.get(f, f))}: mean perceptual distance</td><td>{x['mean_dhash_distance']}/256 bits</td></tr>")
        h.append(f"<tr><td>Question templates · normalised entropy</td><td>{audit['questions']['n_templates']} · {audit['questions']['template_entropy']}</td></tr>")
        h.append(f"<tr><td>Correct-option position balance (entropy, 1 = uniform)</td><td>{b['position_entropy']}</td></tr>")
        h.append(f"<tr><td>Yes / no balance</td><td>{b['yes_no'].get('yes', 0)} / {b['yes_no'].get('no', 0)}</td></tr>")
        h.append(f"<tr><td>Themes covered</td><td>{', '.join(f'{k} {c}' for k, c in audit['coverage']['themes'].items())}</td></tr>")
        h.append("</table></div></section>")

    ns_path = os.path.join(os.path.dirname(os.path.abspath(bench_dir)), "naive_study", "naive_study.json")
    if os.path.exists(ns_path):
        with open(ns_path) as fh:
            h.append(naive_section(json.load(fh), os.path.dirname(ns_path)))
    if probes:
        h.append(probes_section(probes, probe_dir))
    h.append(taxonomy_section(diag, order, runs))

    # sample gallery: one task per family x difficulty
    h.append("<section><h2>Task gallery</h2><p class='sub'>One generated task per family and difficulty, with ground truth and the pixel checks it passed.</p><div class='grid'>")
    seen = set()
    for t in tasks:
        key = (t["family"], t["difficulty"])
        if key in seen:
            continue
        seen.add(key)
        qs = "".join(f"<div class='q'>{esc(q['prompt'])}<br>→ <span class='a'>{esc(q['answer'])}</span>"
                     + (f" <span style='color:#64748b'>(±{q['tolerance']:g})</span>" if q.get("tolerance") and q["tolerance"] >= 1 else "")
                     + f" <span style='color:#94a3b8'>[{esc(q['skill'])}]</span></div>" for q in t["questions"])
        chks = " · ".join(f"✔ {esc(c['name'])}" for c in t["checks"])
        h.append(f"<div class='task'><img src='{thumb(os.path.join(bench_dir, t['image']))}' alt=''><div class='body'>"
                 f"<div class='tag'>{esc(FAMILY_TITLES.get(t['family'], t['family']))} · {DIFFICULTY_NAMES[t['difficulty']]} · seed {t['seed']}</div>{qs}"
                 f"<div class='chk'>{chks}</div></div></div>")
    h.append("</div></section>")

    # failure gallery
    for n in order:
        if runs[n]["meta"].get("kind") == "baseline":
            continue
        wrong = [r for r in runs[n]["records"] if not r["correct"]]
        if not wrong:
            continue
        by_fam = defaultdict(list)
        for r in wrong:
            by_fam[r["family"]].append(r)
        picks = []
        while len(picks) < 9 and any(by_fam.values()):
            for f in list(by_fam):
                if by_fam[f] and len(picks) < 9:
                    picks.append(by_fam[f].pop(0))
        lab, col = KIND_BADGE.get(runs[n]["meta"].get("kind", "api"), ("", "#000"))
        h.append(f"<section><h2>Failure gallery · {esc(n)} <span class='badge' style='background:{col}'>{lab}</span></h2>"
                 f"<p class='sub'>{len(wrong)} wrong of {len(runs[n]['records'])}. A sample across families.</p><div class='grid'>")
        for r in picks:
            t = task_by_id.get(r["task_id"])
            if not t:
                continue
            q = next(q for q in t["questions"] if q["qid"] == r["qid"])
            h.append(f"<div class='task'><img src='{thumb(os.path.join(bench_dir, t['image']), 340)}' alt=''><div class='body'>"
                     f"<div class='tag'>{esc(FAMILY_TITLES.get(t['family'], t['family']))} · {DIFFICULTY_NAMES[t['difficulty']]} · {esc(r['skill'])}</div>"
                     f"<div class='q'>{esc(q['prompt'])}</div><div>Truth: <span class='ok'>{esc(q['answer'])}</span> &nbsp; Model: "
                     f"<span class='bad'>{esc((r['response'] or r.get('error') or '')[:80])}</span></div></div></div>")
        h.append("</div></section>")

    h.append(f"<footer>PixelProof v{esc(manifest['generator_version'])} · master seed {manifest['master_seed']} · built in {manifest['build_seconds']}s"
             + ("" if any_real else " · no real-model runs yet: <code>python -m pixelproof eval --model gemini:gemini-2.5-flash</code>")
             + "</footer></main></body></html>")
    with open(out, "w") as fh:
        fh.write("".join(h))
    return out


def _real_first(models, info):
    return sorted(models, key=lambda m: (0 if info[m].get("kind") == "api" else 1 if info[m].get("kind") == "simulated" else 2, m))


def key_findings(real, sums, diag, probes) -> str:
    items = []
    for m in real:
        s = sums[m]
        fam = sorted(s["by_family"].items(), key=lambda kv: kv[1]["acc"])
        sk = sorted(s["by_skill"].items(), key=lambda kv: kv[1]["acc"])
        items.append(f"<b>{esc(m)}</b> scores <b>{pct(s['acc'])}</b> overall (95% CI {pct(s['ci'][0])}–{pct(s['ci'][1])}, n={s['n']}). "
                     f"Best: {esc(FAMILY_TITLES.get(fam[-1][0], fam[-1][0]))} ({pct(fam[-1][1]['acc'])}); "
                     f"worst: {esc(FAMILY_TITLES.get(fam[0][0], fam[0][0]))} ({pct(fam[0][1]['acc'])}). "
                     f"Weakest skill: <b>{esc(sk[0][0].replace('_', ' '))}</b> ({pct(sk[0][1]['acc'])}).")
        d = diag.get(m, {})
        cb = d.get("counting", {}).get("by_true_count", {})
        if "0-2" in cb and ("6-9" in cb or "10+" in cb):
            hi = cb.get("10+") or cb.get("6-9")
            lab = "10+" if "10+" in cb else "6–9"
            items.append(f"Counting collapses with clutter: exact counts drop from {pct(cb['0-2']['exact'])} (0–2 objects) to "
                         f"{pct(hi['exact'])} ({lab} objects), mean signed error {hi['mean_signed_error']:+.1f}.")
        ch = d.get("choice", {})
        if ch.get("first_option_share_of_wrong") is not None and ch.get("wrong", 0) >= 10:
            items.append(f"Option-order bias: {pct(ch['first_option_share_of_wrong'])} of its wrong multiple-choice answers are simply the "
                         f"first listed option; {ch.get('outside_options', 0)} answers named something that was not an option at all.")
        ex = d.get("existence", {})
        if ex.get("hallucination_rate") is not None:
            items.append(f"Hallucination probe: says <i>yes</i> to {pct(ex['hallucination_rate'])} of questions about objects that are absent.")
        ck = d.get("clock", {})
        tot = sum(ck.values())
        if tot:
            items.append(f"Clock reading: {ck.get('correct', 0)}/{tot} correct; {ck.get('hand_swap', 0)} hour/minute hand swaps, "
                         f"{ck.get('minute_wrong_hour_right', 0)} right hour but wrong minutes.")
        if probes and m in probes:
            pr = probes[m]
            worst = sorted(((v, x) for v, x in pr["variants"].items() if x["kind"] == "invariance"), key=lambda kv: -kv[1]["flip_rate"])
            if worst:
                v, x = worst[0]
                items.append(f"Robustness: changing only the <b>{esc(v)}</b> of an image (same verified answer) flips <b>{pct(x['flip_rate'])}</b> "
                             f"of its answers; overall invariance consistency {pct(pr['invariance_consistency'])}.")
    return ("<section style='border:2px solid #16a34a'><h2>Key findings · real models</h2><p class='sub'>Auto-generated from the evaluation "
            "data below. Every number links to verified tasks.</p><ul style='margin:0;padding-left:20px;line-height:1.65;font-size:14.5px'>"
            + "".join(f"<li>{i}</li>" for i in items) + "</ul></section>")


def curve_svg(curves: dict) -> str:
    W, H, pad = 620, 280, 44
    colors = ["#16a34a", "#2563eb", "#dc2626", "#d97706", "#7c3aed"]
    allx = sorted({x for c in curves.values() for x in c})
    if not allx:
        return ""
    x0, x1 = min(allx), max(allx)
    X = lambda x: pad + 10 + (W - pad - 30) * (x - x0) / max(x1 - x0, 1)
    Y = lambda v: H - pad - (H - 2 * pad) * v
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px">']
    for k in range(0, 101, 25):
        o.append(f'<line x1="{pad}" x2="{W - 20}" y1="{Y(k / 100)}" y2="{Y(k / 100)}" stroke="#e2e8f0"/><text x="{pad - 6}" y="{Y(k / 100) + 4}" font-size="11" text-anchor="end" fill="#64748b">{k}%</text>')
    for x in allx:
        o.append(f'<text x="{X(x)}" y="{H - pad + 16}" font-size="10.5" text-anchor="middle" fill="#334155">{x}</text>')
    o.append(f'<text x="{W / 2}" y="{H - 6}" font-size="12" text-anchor="middle" fill="#334155">number of objects in the scene</text>')
    for i, (name, c) in enumerate(curves.items()):
        col = colors[i % len(colors)]
        pts = " ".join(f"{X(x):.1f},{Y(v['acc']):.1f}" for x, v in sorted(c.items()))
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.5" points="{pts}"/>')
        for x, v in c.items():
            o.append(f'<circle cx="{X(x):.1f}" cy="{Y(v["acc"]):.1f}" r="3.5" fill="{col}"/>')
        o.append(f'<rect x="{W - 190}" y="{14 + 16 * i}" width="12" height="4" fill="{col}"/><text x="{W - 172}" y="{19 + 16 * i}" font-size="11" fill="#334155">{esc(name)}</text>')
    o.append("</svg>")
    return "".join(o)


def probes_section(probes: dict, probe_dir: str) -> str:
    models = [m for m in probes if probes[m].get("kind") != "baseline"] or list(probes)
    h = ["<section><h2>Counterfactual probes · robustness &amp; capability limits</h2><p class='sub'>The <b>same verified scene</b> is "
         "re-rendered with exactly one factor changed. Invariance probes must not change the answer; aid ablations toggle a visual aid; "
         "every variant was re-verified from pixels.</p>"]
    h.append("<table><tr><th>Probe</th><th>Type</th>" + "".join(f"<th colspan='3'>{esc(m)}</th>" for m in models) + "</tr>")
    h.append("<tr><th></th><th></th>" + "".join("<th>acc before → after</th><th>flip rate</th><th>pairs</th>" for _ in models) + "</tr>")
    names = sorted({v for m in models for v in probes[m]["variants"]}, key=lambda v: (probes[models[0]]["variants"].get(v, {}).get("kind", "z"), v))
    desc = {"theme": "colour theme swapped", "noise": "sensor noise + blur + JPEG", "layout": "layout changed (orientation / rotation / row order / numerals)",
            "labels_on": "value labels added", "labels_off": "value labels removed", "numerals_off": "clock numerals removed", "numerals_on": "clock numerals added",
            "framing": "same image; question prefixed with a neutral description", "options_reversed": "same image; answer options listed in reverse order"}
    for v in names:
        row = f"<tr><td><b>{esc(v)}</b><br><span style='color:#64748b;font-size:12px'>{esc(desc.get(v, ''))}</span></td>"
        kind = next((probes[m]["variants"][v]["kind"] for m in models if v in probes[m]["variants"]), "")
        row += f"<td>{esc(kind)}</td>"
        for m in models:
            x = probes[m]["variants"].get(v)
            if not x:
                row += "<td>–</td><td>–</td><td>–</td>"
                continue
            delta = x["var_acc"] - x["base_acc"]
            row += (f"<td>{pct(x['base_acc'])} → <b style='color:{'#b91c1c' if delta < -0.02 else '#15803d' if delta > 0.02 else '#334155'}'>{pct(x['var_acc'])}</b></td>"
                    f"<td style='{heat(1 - x['flip_rate'])}'>{pct(x['flip_rate'])}</td><td>{x['pairs']}</td>")
        h.append(row + "</tr>")
    h.append("<tr><td colspan='2'><b>Invariance consistency</b> (same answer despite irrelevant change)</td>"
             + "".join(f"<td colspan='3' style='{heat(probes[m]['invariance_consistency'])}'><b>{pct(probes[m]['invariance_consistency'])}</b></td>" for m in models) + "</tr>")
    if any(probes[m].get("prompt_consistency") is not None for m in models):
        h.append("<tr><td colspan='2'><b>Prompt consistency</b> (same image, reworded question / reordered options)</td>"
                 + "".join(f"<td colspan='3' style='{heat(probes[m].get('prompt_consistency') or 0)}'><b>{pct(probes[m].get('prompt_consistency'))}</b></td>" for m in models) + "</tr>")
    h.append("</table>")
    curves = {m: probes[m]["counting_curve"] for m in models if probes[m]["counting_curve"]}
    if curves:
        h.append("<div class='two'><div><h3 style='margin:22px 0 4px'>Counting capability curve</h3><p class='sub'>Exact-count accuracy on "
                 "“How many shapes are there?” as the object count grows, every other factor fixed.</p>" + curve_svg(curves) + "</div>"
                 "<div><h3 style='margin:22px 0 4px'>Predicted vs. true count</h3><p class='sub'>Mean answer per true count. The dashed line is "
                 "perfect counting; a flat curve means the model is guessing a typical number.</p>" + pred_svg(curves) + "</div></div>")
    h.append("</section>")
    return "".join(h)


def taxonomy_section(diag: dict, order, runs) -> str:
    models = [m for m in order if runs[m]["meta"].get("kind") != "baseline" and m in diag]
    if not models:
        return ""
    rows = [
        ("Clock: hour/minute hand swap", lambda d: d["clock"].get("hand_swap", 0), lambda d: sum(d["clock"].values())),
        ("Clock: right hour, wrong minutes", lambda d: d["clock"].get("minute_wrong_hour_right", 0), lambda d: sum(d["clock"].values())),
        ("Clock: right minutes, wrong hour", lambda d: d["clock"].get("hour_wrong_minute_right", 0), lambda d: sum(d["clock"].values())),
        ("Counting: under-count", lambda d: d["counting"]["under"], lambda d: d["counting"]["under"] + d["counting"]["over"] + d["counting"]["exact"]),
        ("Counting: over-count", lambda d: d["counting"]["over"], lambda d: d["counting"]["under"] + d["counting"]["over"] + d["counting"]["exact"]),
        ("Existence: hallucinated “yes”", lambda d: d["existence"].get("hallucinated_yes", 0), lambda d: d["existence"].get("absent_total", 0)),
        ("Existence: missed a present object", lambda d: d["existence"].get("missed", 0), lambda d: d["existence"].get("present_total", 0)),
        ("Choice: wrong answer = first listed option", lambda d: d["choice"].get("picked_first_option", 0), lambda d: d["choice"].get("wrong", 0)),
        ("Choice: answered outside the options", lambda d: d["choice"].get("outside_options", 0), lambda d: d["choice"].get("wrong", 0)),
        ("Invoice audit: approved a WRONG bill", lambda d: d.get("audit", {}).get("bad_approved", 0), lambda d: d.get("audit", {}).get("bad_total", 0)),
        ("Invoice audit: flagged a correct bill", lambda d: d.get("audit", {}).get("good_flagged", 0), lambda d: d.get("audit", {}).get("good_total", 0)),
        ("Values: near miss (≤ 2× tolerance)", lambda d: d["values"].get("near_miss", 0), lambda d: d["values"].get("total", 0)),
        ("Values: gross error (> 2× tolerance)", lambda d: d["values"].get("gross_error", 0), lambda d: d["values"].get("total", 0)),
    ]
    h = ["<section><h2>Error taxonomy</h2><p class='sub'>Because the truth is structured, wrong answers are classified automatically. "
         "This shows <i>why</i> a model fails.</p><table><tr><th>Error type</th>" + "".join(f"<th>{esc(m)}</th>" for m in models) + "</tr>"]
    for name, num, den in rows:
        cells = []
        for m in models:
            try:
                n_, d_ = num(diag[m]), den(diag[m])
            except Exception:
                n_, d_ = 0, 0
            cells.append(f"<td>{n_}/{d_}" + (f" <span style='color:#64748b'>({100 * n_ / d_:.0f}%)</span>" if d_ else "") + "</td>")
        h.append(f"<tr><td>{esc(name)}</td>{''.join(cells)}</tr>")
    h.append("<tr><td>Median relative error on value reading</td>" + "".join(
        "<td>" + _pct_or_dash(diag[m]["values"].get("median_relative_error")) + "</td>" for m in models) + "</tr>")
    h.append("</table></section>")
    return "".join(h)


def pred_svg(curves: dict) -> str:
    W, H, pad = 620, 300, 44
    colors = ["#16a34a", "#2563eb", "#dc2626", "#d97706"]
    xs = sorted({int(x) for c in curves.values() for x in c})
    if not xs:
        return ""
    mx = max(xs)
    X = lambda x: pad + 10 + (W - pad - 30) * (x - 1) / max(mx - 1, 1)
    Y = lambda v: H - pad - (H - 2 * pad) * min(v, mx) / mx
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="max-width:{W}px">']
    for k in range(0, mx + 1, 4):
        o.append(f'<line x1="{pad}" x2="{W - 20}" y1="{Y(k)}" y2="{Y(k)}" stroke="#e2e8f0"/><text x="{pad - 6}" y="{Y(k) + 4}" font-size="11" text-anchor="end" fill="#64748b">{k}</text>')
    for x in xs:
        o.append(f'<text x="{X(x)}" y="{H - pad + 16}" font-size="10.5" text-anchor="middle" fill="#334155">{x}</text>')
    o.append(f'<line x1="{X(1)}" y1="{Y(1)}" x2="{X(mx)}" y2="{Y(mx)}" stroke="#94a3b8" stroke-dasharray="6 5" stroke-width="2"/>')
    o.append(f'<text x="{W / 2}" y="{H - 6}" font-size="12" text-anchor="middle" fill="#334155">true number of objects</text>')
    for i, (name, c) in enumerate(curves.items()):
        col = colors[i % len(colors)]
        pts = [(X(int(x)), Y(v["mean_pred"])) for x, v in sorted(c.items(), key=lambda kv: int(kv[0])) if v.get("mean_pred") is not None]
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.5" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}"/>')
        for a, b in pts:
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{col}"/>')
        o.append(f'<rect x="{pad + 20}" y="{14 + 16 * i}" width="12" height="4" fill="{col}"/><text x="{pad + 38}" y="{19 + 16 * i}" font-size="11" fill="#334155">{esc(name)} (mean answer)</text>')
    o.append("</svg>")
    return "".join(o)


def naive_section(ns: dict, base_dir: str) -> str:
    P = ns["pipelines"]
    fams = sorted(P["naive"]["families"])
    h = ["<section style='border:2px solid #dc2626'><h2>Why verification matters · naive-generator study</h2><p class='sub'>Same scene sampler and "
         "renderer, three pipelines. We render one attempt per seed and run the independent pixel verifier on it. A failed check means "
         "at least one label that the pixels contradict or cannot support (overlapping shapes, hidden lines, equal bars, hands on top of each other, "
         f"1% slices). {ns['per_cell']} seeds per family × difficulty.</p>"]
    h.append("<div class='cards'>" + "".join(
        f"<div class='card'><b style='color:{c}'>{pct(x)}</b><span>{l}</span></div>" for x, l, c in [
            (P["naive"]["label_error_rate"], "naive generator: tasks with a wrong / unprovable label", "#dc2626"),
            (P["guarded"]["label_error_rate"], "guards only, no pixel verification", "#d97706"),
            (0.0, "PixelProof: guards + pixel verification + resampling", "#16a34a")]) + "</div>")
    h.append("<table><tr><th>Family</th><th>Naive</th><th>Guarded only</th><th>PixelProof</th></tr>")
    for f in fams:
        a, b = P["naive"]["families"][f], P["guarded"]["families"].get(f, {})
        h.append(f"<tr><td>{esc(FAMILY_TITLES.get(f, f))}</td><td style='{heat(1 - a['label_error_rate'])}'>{pct(a['label_error_rate'])} "
                 f"<span style='color:#64748b'>({a['label_errors']}/{a['produced']})</span></td><td style='{heat(1 - b.get('label_error_rate', 0))}'>"
                 f"{pct(b.get('label_error_rate'))}</td><td style='{heat(1)}'>0%</td></tr>")
    h.append("</table>")
    ex = ns.get("examples", [])[:4]
    if ex:
        h.append("<div class='grid' style='margin-top:16px'>")
        for e in ex:
            h.append(f"<div class='task'><img src='{thumb(os.path.join(base_dir, e['file']), 300)}' alt=''><div class='body'><div class='tag'>"
                     f"{esc(FAMILY_TITLES.get(e['family'], e['family']))} · naive output, rejected by PixelProof</div>"
                     f"<div style='font-size:12px;color:#b91c1c'>{esc(e['failed'][0][:160])}</div></div></div>")
        h.append("</div>")
    h.append("<p class='sub' style='margin-top:10px'>Receipts have no ambiguity guards to remove, so their naive rate is 0% by construction. Their "
             "protection comes from OCR read-back, which mutation testing exercises.</p></section>")
    return "".join(h)
