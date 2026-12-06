"""Builds the pitch deck from live results: docs/deck.html -> PixelProof_Pitch.pdf + PixelProof_Pitch.pptx.

    python docs/make_figures.py && python docs/build_deck.py
Requires playwright (pip install playwright && python -m playwright install chromium) and python-pptx.
"""
import base64
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
IMG = os.path.join(DOCS, "img")
GITHUB = os.environ.get("PIXELPROOF_GITHUB", "github.com/matricphase-dot/pixelproof")
LIVE = os.environ.get("PIXELPROOF_LIVE", "pixelproof-axxg.onrender.com")
RM = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "validation", "metrics.json")))

audit = json.load(open(os.path.join(ROOT, "bench", "audit.json")))
man = json.load(open(os.path.join(ROOT, "bench", "manifest.json")))
RS = json.load(open(os.path.join(DOCS, "results_summary.json"))) if os.path.exists(os.path.join(DOCS, "results_summary.json")) else {}
LB, DG, PR = RS.get("leaderboard", {}), RS.get("diagnosis", {}), RS.get("probes", {})
REAL = sorted([m for m in LB if m.startswith("local:") or (":" in m and not m.startswith("sim:"))], reverse=True)
MAIN = "local:smolvlm-256m" if "local:smolvlm-256m" in LB else (REAL[0] if REAL else None)
TESTS = 57
NS = RS.get("naive_study", {})
INV = RS.get("invoice", {})
mt, rep, ver, vis, bias = audit["mutation_testing"], audit["reproducibility"], audit["verification"], audit["visual"], audit["bias"]


def P(x):
    return f"{100 * x:.0f}%"


def NICE(m):
    return {"local:smolvlm-256m": "SmolVLM-256M", "local:smolvlm-500m": "SmolVLM-500M", "random": "Random chance"}.get(m, m)



def make_qr(url, name):
    """QR code PNG (black on white, quiet zone) saved into docs/img/ for the slides."""
    try:
        import qrcode
    except ImportError:
        return
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=16, border=2)
    q.add_data(url)
    q.make(fit=True)
    q.make_image(fill_color="black", back_color="white").save(os.path.join(IMG, name))


def img(name):
    p = os.path.join(IMG, name)
    if not os.path.exists(p):
        return ""
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()


CSS = """
@page{size:1920px 1080px;margin:0}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Inter,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;background:#0b1220}
.slide{width:1920px;height:1080px;position:relative;overflow:hidden;background:#fff;page-break-after:always;padding:84px 110px}
.dark{background:radial-gradient(1200px 700px at 85% 15%,#1e3a8a 0%,#0f172a 55%,#0b1220 100%);color:#fff}
.kicker{font-size:22px;letter-spacing:3px;text-transform:uppercase;color:#2563eb;font-weight:800}
.dark .kicker{color:#93c5fd}
h1{font-size:64px;line-height:1.08;letter-spacing:-1.5px;margin:14px 0 34px;font-weight:800}
h2{font-size:30px;margin-bottom:14px}
p,li{font-size:28px;line-height:1.45}
ul{list-style:none} li{padding-left:40px;position:relative;margin:0 0 18px}
li:before{content:'';position:absolute;left:4px;top:15px;width:16px;height:16px;border-radius:4px;background:#2563eb}
.dark li:before{background:#60a5fa}
.muted{color:#64748b}.dark .muted{color:#94a3b8}
.grid2{display:grid;grid-template-columns:1.15fr .85fr;gap:60px;align-items:start}
.grid2e{display:grid;grid-template-columns:1fr 1fr;gap:56px;align-items:start}
.card{background:#f1f5f9;border-radius:22px;padding:28px 32px}
.dark .card{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12)}
.big{font-size:76px;font-weight:800;letter-spacing:-2px;color:#2563eb;line-height:1}
.dark .big{color:#fff}
.lbl{font-size:21px;color:#64748b;margin-top:10px;line-height:1.3}
.dark .lbl{color:#cbd5e1}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:26px}
.pill{display:inline-block;background:#dbeafe;color:#1e40af;border-radius:999px;padding:8px 18px;font-size:21px;font-weight:700;margin:0 10px 12px 0}
.pipe{display:grid;grid-template-columns:repeat(7,1fr);gap:16px;margin:10px 0 40px}
.step{background:#f1f5f9;border-radius:18px;padding:22px 18px;min-height:190px}
.step b{display:block;color:#1e3a8a;font-size:25px;margin-bottom:8px}.step span{font-size:20px;line-height:1.35;color:#334155}
.step.hot{background:#2563eb}.step.hot b,.step.hot span{color:#fff}
table{border-collapse:collapse;width:100%}td{font-size:23px;padding:14px 16px;border-bottom:1px solid #e2e8f0;vertical-align:top}
td:first-child{font-weight:800;color:#1e3a8a;width:150px}
.term{background:#0b1220;color:#e2e8f0;border-radius:20px;padding:34px 38px;font-family:Consolas,Menlo,monospace;font-size:24px;line-height:1.6}
.term .c{color:#93c5fd}.term .o{color:#86efac}
.foot{position:absolute;left:110px;right:110px;bottom:40px;font-size:18px;color:#94a3b8;display:flex;justify-content:space-between}
.figure{width:100%;border-radius:14px;border:1px solid #e2e8f0}
.tag{display:inline-block;font-size:17px;font-weight:800;color:#fff;background:#16a34a;border-radius:999px;padding:5px 14px;vertical-align:middle;margin-left:10px;letter-spacing:.5px}
"""


_SLIDE = [1]


def foot(_n=None):
    _SLIDE[0] += 1
    return f"<div class='foot'><span>PixelProof · Innodata AI Hackathon 2026 · Challenge 02</span><span>{_SLIDE[0]}</span></div>"


def same_subset():
    import json as _j
    if len(REAL) < 2:
        return None
    runs = {}
    for m in REAL:
        f = os.path.join(ROOT, "bench", "runs", m.replace(":", "_"), "responses.jsonl")
        if not os.path.exists(f):
            return None
        runs[m] = {r["qid"]: r["correct"] for r in map(_j.loads, open(f))}
    small, big = sorted(REAL, key=lambda m: len(runs[m]))[:2]
    ids = [q for q in runs[small] if q in runs[big]]
    if not ids:
        return None
    acc = lambda m: sum(runs[m][q] for q in ids) / len(ids)
    a, b = sorted([small, big], key=acc)
    return (a, acc(a)), (b, acc(b)), len(ids)


def slides():
    S = []
    n_real = len(REAL)
    real_line = (f"real VLM{'s' if n_real != 1 else ''} evaluated offline" if n_real else "any VLM, one flag")
    make_qr("https://" + LIVE, "qr_live.png")
    make_qr("https://" + GITHUB, "qr_github.png")
    QRL = "<img src='" + img("qr_live.png") + "' style='width:100%;display:block;border-radius:10px'>"
    QRG = "<img src='" + img("qr_github.png") + "' style='width:100%;display:block;border-radius:10px'>"
    # 1 title
    S.append(f"""<div class='slide dark'>
<div class='kicker'>Innodata AI Hackathon 2026 · Challenge 02 · Visual Task Factory</div>
<div class='grid2' style='margin-top:70px'>
 <div><div style='font-size:132px;font-weight:900;letter-spacing:-4px;line-height:1'>PixelProof</div>
 <p style='font-size:40px;line-height:1.3;margin:34px 0 46px;color:#cbd5e1'>A self-verifying visual task factory: <b style='color:#fff'>every answer is proven from the pixels</b> before any AI model is tested on it.</p>
 <div style='display:flex;align-items:center;gap:30px'><div style='width:150px;background:#fff;padding:8px;border-radius:14px'>{QRL}</div>
 <p style='font-size:28px;margin:0'><b>Aditya Mehra</b><br><span class='muted'>aadityamehra289@gmail.com</span><br><span style='color:#93c5fd;font-size:24px'>Scan to try it live · {LIVE}</span></p></div></div>
 <div><img src='{img("families.png")}' style='width:100%;border-radius:18px;box-shadow:0 30px 80px rgba(0,0,0,.5)'></div>
</div>
<div class='stats' style='position:absolute;left:110px;right:110px;bottom:70px'>
 <div class='card'><div class='big'>{man['n_tasks']}</div><div class='lbl'>verified images · {man['n_questions']} questions</div></div>
 <div class='card'><div class='big'>{mt['detected']}/{mt['injected']}</div><div class='lbl'>injected label errors caught</div></div>
 <div class='card'><div class='big'>{rep['identical']}/{rep['checked']}</div><div class='lbl'>bit-exact regenerations from seed</div></div>
 <div class='card'><div class='big'>{(P(NS['naive']['label_error_rate']) + ' → 0%') if NS.get('naive') else (n_real or '∞')}</div><div class='lbl'>{'wrong labels: naive generator → PixelProof' if NS.get('naive') else real_line}</div></div>
</div></div>""")
    # 2 problem
    S.append(f"""<div class='slide'><div class='kicker'>The problem</div><h1>Vision models are deployed faster<br>than anyone can check them</h1>
<div class='grid2'><ul>
<li>VLMs now read dashboards, invoices, charts and gauges in production. A misread bar is a <b>silent, confident error</b>.</li>
<li>Static benchmarks go stale and <b>leak into training data</b>. Scores rise without the skill improving.</li>
<li>Synthetic generators <b>trust their own renderer</b>. Overlapping labels, clipped bars or hidden lines make the “ground truth” wrong, and models get penalised for being right.</li>
<li>One accuracy number hides <b>where and why</b> a model fails.</li></ul>
<div class='card' style='padding:40px'><h2 style='color:#2563eb'>What evaluators need</h2><ul>
<li>Unlimited, fresh, uncontaminated tasks</li><li>Labels that are <b>provably</b> correct</li><li>Controllable difficulty</li><li>Skill-level and error-level diagnostics</li><li>Works with any model, cheaply</li></ul></div></div>{foot()}</div>""")
    # 3 solution
    S.append(f"""<div class='slide'><div class='kicker'>Our solution</div><h1>Every task is a claim that must be proven from pixels</h1>
<div class='pipe'>
<div class='step'><b>1 Sample</b><span>seeded scene spec: values, objects, style</span></div>
<div class='step'><b>2 Guard</b><span>reject ties, occlusion, overlaps, near-equal values</span></div>
<div class='step'><b>3 Render</b><span>themes, layouts, noise, blur, JPEG</span></div>
<div class='step'><b>4 Ask</b><span>{audit['questions']['n_templates']} templates; truth from the spec</span></div>
<div class='step hot'><b>5 Verify</b><span>independent CV reads the image back and re-answers</span></div>
<div class='step'><b>6 Accept</b><span>or resample and log why</span></div>
<div class='step'><b>7 Evaluate</b><span>any VLM → taxonomy, probes, report</span></div></div>
<div class='grid2e'>
<div class='card'><h2>Two independent code paths must agree</h2><p><b>A</b>: the answer computed from the scene spec (what we meant to draw).<br><b>B</b>: the answer re-derived from pixels by computer vision (what was actually drawn).</p></div>
<div class='card'><h2>Result</h2><p>{ver['total_generation_attempts']} attempts → <b>{ver['accepted']} accepted ({100 * ver['acceptance_rate']:.1f}%)</b>. The rejects are exactly the ambiguous cases a human would argue about.</p></div>
</div>{foot()}</div>""")
    # 4 breadth
    S.append(f"""<div class='slide'><div class='kicker'>Breadth</div><h1>{len(man['families'])} task families · 9 skills · 3 difficulty levels</h1>
<div class='grid2'><img src='{img("families.png")}' class='figure'>
<div><ul style='margin-bottom:24px'>
<li><b>Charts</b>: extremes, precise values, trends, part-to-whole, arithmetic</li>
<li><b>Shapes</b>: counting to 21, zero-count hallucination probes, spatial relations</li>
<li><b>Tables</b>: OCR lookup, argmax, filtering, sums</li>
<li><b>Clocks</b>: hour vs minute hand, Roman or no numerals, distractor second hand</li>
<li><b>GST invoices</b> <span class='tag'>NEW</span>: document OCR, line-item counting, sums, and <b>auditing</b>: “does this bill add up?” (half contain a planted error)</li></ul>
<div>{''.join(f"<span class='pill'>{x}</span>" for x in ['counting','comparison','value reading','OCR lookup','spatial','existence','time reading','reasoning','trend'])}</div></div></div>{foot()}</div>""")
    # 5 validation
    S.append(f"""<div class='slide'><div class='kicker'>Accuracy &amp; validation</div><h1>We verify the answers, then we test the verifiers</h1>
<div class='grid2'><table>
<tr><td>Shapes</td><td>colour masks → connected components → contour classifier → counts, positions, sizes</td></tr>
<tr><td>Bars</td><td>pixel run per bar + axis calibration → values (±1.5% of axis)</td></tr>
<tr><td>Lines</td><td>nearest-palette pixel classification per tick → values + occlusion check</td></tr>
<tr><td>Pie</td><td>slice pixel areas → percentages (±1.2 pp)</td></tr>
<tr><td>Tables</td><td>built-in glyph-template OCR reads every number back</td></tr>
<tr><td>Clocks</td><td>radial darkness profiles → minute &amp; hour hand angles → time</td></tr>
<tr><td>Invoices</td><td>OCR of every printed number + row count from ink profile → arithmetic re-checked</td></tr>
<tr><td>All</td><td>answer must be <b>separable</b> from pixel evidence by more than 2× measurement tolerance</td></tr></table>
<div><div class='card' style='background:#0f172a;color:#fff;margin-bottom:24px'><div class='kicker' style='color:#93c5fd'>Mutation testing</div>
<div class='big' style='color:#fff;font-size:110px;margin:10px 0'>{mt['detected']}/{mt['injected']}</div>
<p style='font-size:24px;color:#cbd5e1'>injected label bugs caught: bar shifted 10%, shape recoloured or deleted, 5 pp moved between slices, table cell +1, clock 7 min off, invoice qty +1</p></div>
<div class='grid2e' style='gap:24px'><div class='card'><div class='big' style='font-size:58px'>{RM['checks_passed']}/{RM['checks_total']}</div><div class='lbl'>one-command reproduction checks: full rebuild, same SHA-256</div></div>
<div class='card'><div class='big' style='font-size:58px'>{TESTS}</div><div class='lbl'>automated tests + CI</div></div></div></div></div>{foot()}</div>""")
    # 5b naive-generator study
    if NS.get("naive"):
        nv, gd = NS["naive"], NS["guarded"]
        S.append(f"""<div class='slide'><div class='kicker'>Accuracy &amp; validation · evidence</div><h1>Without verification, {P(nv['label_error_rate'])} of synthetic labels are wrong</h1>
<div class='grid2' style='grid-template-columns:1.25fr .75fr'><div><img src='{img("fig_naive.png")}' class='figure' style='margin-bottom:16px'><img src='{img("fig_naive_examples.png")}' class='figure'></div>
<ul style='font-size:25px'><li>Same sampler and renderer, three pipelines. One attempt per seed, then the <b>independent pixel verifier</b> judges it.</li>
<li><b>Naive</b> generator (no guards, no verification): <b style='color:#dc2626'>{P(nv['label_error_rate'])}</b> of tasks carry a wrong or unprovable label.</li>
<li><b>Guards only</b>: still <b style='color:#d97706'>{gd['label_error_rate']*100:.1f}%</b>, e.g. hidden points on line charts. Rules alone are not enough.</li>
<li><b>PixelProof</b> ships <b style='color:#16a34a'>0%</b>: every task passes every pixel check, and mutation testing proves those checks fire.</li></ul></div>{foot()}</div>""")
    # 6 variation
    S.append(f"""<div class='slide'><div class='kicker'>Meaningful variation</div><h1>Diverse by construction, audited by measurement</h1>
<div class='stats' style='margin-bottom:44px'>
<div class='card'><div class='big'>{vis['unique_scene_specs']}/{audit['n_tasks']}</div><div class='lbl'>unique scene specifications</div></div>
<div class='card'><div class='big'>{vis['exact_duplicate_images']}</div><div class='lbl'>exact duplicate images</div></div>
<div class='card'><div class='big'>{bias['position_entropy']}</div><div class='lbl'>answer-position entropy (1 = no bias)</div></div>
<div class='card'><div class='big'>{audit['questions']['n_templates']}</div><div class='lbl'>question templates</div></div></div>
<ul><li>Perceptual-hash audit: <b>{vis['near_duplicate_pairs']}</b> near-duplicate pairs out of {vis['pairs_compared']:,}</li>
<li>Counting answers range from 0 to 21, including zero-count hallucination probes. Yes/no and left/right answers are balanced, so there are no answer shortcuts.</li>
<li>6 vocabularies × scales 10–5000 × 3 themes × orientations × numeral styles × capture artefacts</li>
<li>Fixed seeds give a frozen regression set. New seeds give a fresh, uncontaminated benchmark. Dataset SHA-256 is in the manifest.</li></ul>{foot()}</div>""")
    # 7 real results
    if REAL:
        items = []
        for m in REAL:
            L = LB[m]
            fam = sorted(L["by_family"].items(), key=lambda kv: kv[1])
            sk = sorted(L["by_skill"].items(), key=lambda kv: kv[1])
            items.append(f"<li><b>{NICE(m)}</b>: {P(L['acc'])} overall (n={L['n']}). Best on {fam[-1][0]} ({P(fam[-1][1])}), worst on {fam[0][0]} ({P(fam[0][1])}). Weakest skill: <b>{sk[0][0].replace('_', ' ')}</b>.</li>")
        pair = same_subset()
        if pair:
            (ma, aa), (mb, ab), n = pair
            items.append(f"<li><b>Scale helps, but not everywhere</b>: on the identical {n} questions, {NICE(ma)} {P(aa)} → {NICE(mb)} <b>{P(ab)}</b>. Clocks stay near zero for both.</li>")
        d = DG.get(MAIN, {})
        cb = d.get("counting", {}).get("by_true_count", {})
        if "0-2" in cb and ("6-9" in cb or "10+" in cb):
            hi = cb.get("10+") or cb.get("6-9")
            items.append(f"<li>Counting collapses with clutter: {P(cb['0-2']['exact'])} exact at 0–2 objects → <b>{P(hi['exact'])}</b> at {'10+' if '10+' in cb else '6–9'}.</li>")
        ck = d.get("clock", {})
        if sum(ck.values()):
            items.append(f"<li>Clocks: <b>{ck.get('correct', 0)}/{sum(ck.values())}</b> read correctly.</li>")
        S.append(f"""<div class='slide'><div class='kicker'>Results <span class='tag'>REAL MODELS</span></div><h1>Real models on verified truth</h1>
<div class='grid2'><img src='{img("fig_leaderboard.png")}' class='figure'><ul style='font-size:25px'>{''.join(items)}</ul></div>
<p class='muted' style='font-size:22px;margin-top:22px'>Runs fully offline on 2 CPU cores via ONNX Runtime, no API key. Gemini, OpenAI, Claude, Grok, OpenRouter and Ollama plug in with one flag.</p>{foot()}</div>""")
    # 7b invoices
    if INV and MAIN in INV:
        iv = INV[MAIN]
        da = DG.get(MAIN, {}).get("audit", {})
        S.append(f"""<div class='slide'><div class='kicker'>Results · documents <span class='tag'>REAL MODELS</span></div><h1>Models can read a bill. They cannot check it.</h1>
<div class='grid2' style='grid-template-columns:1.2fr .8fr'><img src='{img("fig_invoice.png")}' class='figure'>
<ul style='font-size:25px'><li>{NICE(MAIN)} reads the printed total correctly <b>{iv['total_payable']:.0f}%</b> of the time.</li>
<li>But asked “does this bill add up?” it is right only <b>{iv['audit']:.0f}%</b> of the time, worse than a coin flip{f", and approves {da.get('bad_approved', 0)} of {da.get('bad_total', 0)} wrong bills" if da.get('bad_total') else ""}.</li>
{(lambda B, db: f"<li>The bigger <b>500M</b> model reads the total <b>{B['total_payable']:.0f}%</b> right, yet <b style='color:#dc2626'>approves {db.get('bad_approved', 0)} of {db.get('bad_total', 0)} wrong bills</b>.</li>" if B else "")(INV.get('local:smolvlm-500m'), DG.get('local:smolvlm-500m', {}).get('audit', {}))}
<li>Counting line items: <b>{iv['item_count']:.0f}%</b>. Summing quantities: <b>{iv['total_qty']:.0f}%</b>.</li>
<li>This is the gap that matters for invoice processing, expense claims and KYC: <b>reading ≠ reasoning</b>.</li></ul></div>{foot()}</div>""")
    # 8 probes
    pm = MAIN if MAIN in PR else next((k for k in PR if k not in ("oracle", "random")), None)
    if pm:
        vs = PR[pm]["variants"]
        inv = sorted([(v, x) for v, x in vs.items() if x["kind"] == "invariance"], key=lambda kv: -kv[1]["flip_rate"])
        cc = PR[pm].get("counting_curve", {})
        ks = sorted(cc, key=lambda k: int(k))
        S.append(f"""<div class='slide'><div class='kicker'>Originality · counterfactual probes</div><h1>Same scene, one change. Does the answer survive?</h1>
<div class='grid2'><div><img src='{img("fig_probes.png")}' class='figure' style='margin-bottom:18px'><img src='{img("fig_counting.png")}' class='figure'></div>
<ul style='font-size:25px'><li>We own the generator, so we re-render the <b>exact same verified scene</b> with one factor changed. The correct answer provably stays the same.</li>
<li>{NICE(pm)} gives the same answer in only <b>{P(PR[pm]['invariance_consistency'])}</b> of cases where nothing relevant changed.</li>
{f"<li>Most fragile: changing the <b>{inv[0][0]}</b> flips <b>{P(inv[0][1]['flip_rate'])}</b> of its answers.</li>" if inv else ""}
{f"<li>Counting sweep (1–{ks[-1]} objects, everything else fixed): at {ks[-1]} objects the mean answer is <b>{cc[ks[-1]]['mean_pred']:.0f}</b>; at 1 object it is {cc[ks[0]]['mean_pred']:.1f}. It over-counts tiny scenes and under-counts busy ones by ~40%.</li>" if ks and cc[ks[-1]].get('mean_pred') is not None else ""}
{f"<li>Same image, reworded question or <b>reversed answer options</b>: same answer in only <b>{P(PR[pm]['prompt_consistency'])}</b> of cases.</li>" if PR[pm].get('prompt_consistency') is not None else ""}
<li>Static datasets can't do this because they can't re-render their own images.</li></ul></div>{foot()}</div>""")
    # 9 taxonomy
    if MAIN and MAIN in DG:
        d = DG[MAIN]
        cards = []
        ck = d.get("clock", {})
        tot = sum(ck.values())
        if tot:
            cards.append((f"{ck.get('correct', 0)}/{tot}", "clock times read correctly"))
        c = d.get("counting", {})
        if c.get("under", 0) + c.get("over", 0):
            cards.append((f"{c['under']} vs {c['over']}", "under-counts vs over-counts"))
        ex = d.get("existence", {})
        if ex.get("miss_rate") is not None and ex.get("present_total"):
            cards.append((P(ex["miss_rate"]), f"say “no” to objects that ARE there (only {P(ex.get('hallucination_rate', 0))} false “yes”)"))
        ch = d.get("choice", {})
        if ch.get("first_option_share_of_wrong") is not None:
            cards.append((P(ch["first_option_share_of_wrong"]), "of wrong multiple-choice answers = first listed option"))
        if ch.get("wrong"):
            cards.append((f"{ch.get('outside_options', 0)}/{ch['wrong']}", "wrong answers that were not even an option"))
        v = d.get("values", {})
        if v.get("median_relative_error") is not None:
            cards.append((P(v["median_relative_error"]), "median relative error reading values"))
        S.append(f"""<div class='slide'><div class='kicker'>Diagnostics</div><h1>Error taxonomy: why answers are wrong</h1>
<div style='display:grid;grid-template-columns:repeat(3,1fr);gap:28px'>{''.join(f"<div class='card' style='min-height:230px'><div class='big'>{b}</div><div class='lbl' style='font-size:25px;color:#334155'>{s}</div></div>" for b, s in cards[:6])}</div>
<p class='muted' style='margin-top:40px;font-size:25px'>Measured on {NICE(MAIN)} (real model). Structured, verified truth lets every wrong answer be classified automatically: hand swap, off-by-one, hallucination, option-order bias, near miss vs gross error.</p>{foot()}</div>""")
    # 10 demo
    S.append(f"""<div class='slide'><div class='kicker'>Working product · live web app</div><h1>A product, not a script: deploy it from GitHub in minutes</h1>
<div class='grid2' style='grid-template-columns:1.15fr .85fr'><div><img src='{img("web_evaluate_slide.jpg")}' class='figure'></div>
<div><ul style='font-size:23px;margin-bottom:8px'><li><b>Benchmark your model</b>: pick Gemini, GPT, Claude, Grok, OpenRouter or any OpenAI-compatible server, paste <i>your</i> key (held in memory only), get accuracy + CI vs reference models on the same verified questions, plus a failure gallery</li>
<li><b>Dataset generator</b>: choose families, difficulty, size and seed → download pixel-verified data (native, LLaVA, HF, OpenAI)</li>
<li><b>Playground</b>: generate any task, see every pixel check, beat the AI</li>
</ul><div style='display:flex;align-items:center;gap:26px;margin-top:6px'><div style='width:150px;flex:none;border:2px solid #e2e8f0;padding:6px;border-radius:14px'>{QRL}</div><p style='font-size:24px;margin:0'><b>Scan to try it live</b><br><span style='color:#2563eb'>{LIVE}</span><br><span class='muted'>Docker · Render · <code>/healthz</code></span></p></div></div></div>{foot()}</div>""")
    # 11 engineering
    S.append(f"""<div class='slide'><div class='kicker'>Engineering</div><h1>Built to be reused</h1>
<div class='grid2e'><ul style='font-size:26px'>
<li>Plugin architecture: a new family is about 150 lines (sample → render → questions → verify)</li>
<li>Factory, audit, probes, evaluation, report and playground pick it up automatically</li>
<li>Cached, resumable, concurrent evaluation with rate limiting and retry</li>
<li>Robust answer parsing (“five”, “quarter past three”, <code>&lt;think&gt;</code> traces), Wilson 95% CIs</li>
<li>Export verified data for training: <b>LLaVA</b>, <b>Hugging Face</b> and <b>OpenAI</b> formats with provenance</li>
<li>{TESTS} tests + GitHub Actions CI. The benchmark builds in about 25 s</li></ul>
<div class='term'><span class='c'>$ python -m pixelproof demo</span><br><span class='o'>  {man['n_tasks']} verified tasks · {man['n_questions']} questions</span><br>
<span class='c'>$ python -m pixelproof eval --model local:smolvlm-256m</span><br><span class='c'>$ python -m pixelproof eval --model gemini:gemini-2.5-flash</span><br>
<span class='c'>$ python -m pixelproof probes</span><br><span class='c'>$ python -m pixelproof naive-study</span><br><span class='c'>$ python -m pixelproof export --format llava</span><br><span class='c'>$ python -m pixelproof audit</span><br><span class='o'>  {mt['detected']}/{mt['injected']} mutations caught</span><br>
<span class='c'>$ pytest -q</span><span class='o'>  {TESTS} passed</span></div></div>{foot()}</div>""")
    # 12 impact
    S.append(f"""<div class='slide'><div class='kicker'>Practical impact</div><h1>Who uses this tomorrow</h1>
<div style='display:grid;grid-template-columns:repeat(4,1fr);gap:26px;margin-bottom:46px'>
<div class='card'><h2 style='color:#2563eb'>Model selection</h2><p style='font-size:23px'>Check that a VLM can really read your charts, tables and gauges before you ship it.</p></div>
<div class='card'><h2 style='color:#2563eb'>Regression tests</h2><p style='font-size:23px'>Frozen seeds catch regressions. Fresh seeds rule out contamination.</p></div>
<div class='card'><h2 style='color:#2563eb'>Training data</h2><p style='font-size:23px'>Unlimited verified image–QA pairs, exported to LLaVA / HF / OpenAI formats.</p></div>
<div class='card'><h2 style='color:#2563eb'>Targeted fixes</h2><p style='font-size:23px'>Taxonomy and probes show exactly which capability to fix.</p></div></div>
<h2>Roadmap</h2><ul style='font-size:26px'><li>Invoices, forms and IDs in Indic scripts (Hindi, Tamil…) verified by the same OCR approach</li>
<li>Adaptive difficulty search: automatically find each model's breaking point</li><li>Maps, flowcharts, gauges, multi-panel dashboards, multi-image and video</li></ul>{foot()}</div>""")
    # 13 close
    S.append(f"""<div class='slide dark' style='display:flex;align-items:center;gap:80px'>
<div style='flex:1'><div style='font-size:140px;font-weight:900;letter-spacing:-4px'>PixelProof</div>
<p style='font-size:50px;color:#93c5fd;margin:20px 0 60px'>Don't trust the label. Prove it from the pixels.</p>
<p style='font-size:30px;color:#cbd5e1'>Live demo: <b style='color:#fff'>{LIVE}</b><br>Code: <b style='color:#fff'>{GITHUB}</b><br>Aditya Mehra · aadityamehra289@gmail.com</p></div>
<div style='display:flex;flex-direction:column;gap:36px;width:300px;flex:none'>
<div style='text-align:center'><div style='background:#fff;padding:12px;border-radius:18px'>{QRL}</div><p style='font-size:26px;margin:12px 0 0;color:#fff'><b>Try it live</b></p></div>
<div style='text-align:center'><div style='background:#fff;padding:12px;border-radius:18px'>{QRG}</div><p style='font-size:26px;margin:12px 0 0;color:#fff'><b>Source code</b></p></div></div></div>""")
    return S


def main():
    S = slides()
    head = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
    hp = os.path.join(DOCS, "deck.html")
    open(hp, "w").write(head + "".join(S) + "</body></html>")
    from PIL import Image
    from playwright.sync_api import sync_playwright
    shots = []
    os.makedirs(os.path.join(DOCS, "slides"), exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for i, sl in enumerate(S):            # render each slide alone -> pixel-exact screenshots
            pg.set_content(head + sl + "</body></html>")
            pg.wait_for_timeout(250)
            f = os.path.join(DOCS, "slides", f"slide_{i + 1:02d}.png")
            pg.screenshot(path=f, clip={"x": 0, "y": 0, "width": 1920, "height": 1080})
            shots.append(f)
        b.close()
    ims = [Image.open(f).convert("RGB") for f in shots]
    ims[0].save(os.path.join(DOCS, "PixelProof_Pitch.pdf"), save_all=True, append_images=ims[1:], resolution=144)
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for f in shots:
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.shapes.add_picture(f, 0, 0, width=prs.slide_width, height=prs.slide_height)
    prs.save(os.path.join(DOCS, "PixelProof_Pitch.pptx"))
    print(f"deck: {len(shots)} slides -> docs/PixelProof_Pitch.pdf, docs/PixelProof_Pitch.pptx, docs/slides/*.png")


if __name__ == "__main__":
    sys.exit(main())
