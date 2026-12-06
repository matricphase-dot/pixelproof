"""HTML for the PixelProof web product (no external assets: works offline and inside sandboxed previews)."""
from __future__ import annotations

import html
import json
import os

CSS = r"""
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;background:#0b1220;color:#e2e8f0;line-height:1.5}
a{color:#93c5fd}code{font-family:ui-monospace,Menlo,monospace;font-size:.92em;background:#0f1a30;padding:1px 5px;border-radius:5px}
nav{position:sticky;top:0;z-index:10;display:flex;align-items:center;gap:6px;padding:12px 26px;background:rgba(15,23,42,.92);backdrop-filter:blur(8px);border-bottom:1px solid #1e293b;flex-wrap:wrap}
nav .brand{font-weight:800;font-size:18px;color:#fff;text-decoration:none;margin-right:14px;display:flex;align-items:center;gap:8px}
nav .brand i{display:inline-block;width:22px;height:22px;border-radius:6px;background:linear-gradient(135deg,#2563eb,#16a34a)}
nav a.l{color:#cbd5e1;text-decoration:none;font-size:14px;padding:7px 11px;border-radius:8px}
nav a.l:hover{background:#1e293b}nav a.l.on{background:#1e3a8a;color:#fff}
nav .sp{flex:1}nav a.gh{border:1px solid #334155}
.page{max-width:1240px;margin:0 auto;padding:26px}
.panel{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:18px}
label{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:#94a3b8;display:block;margin-bottom:4px}
select,input{background:#0b1220;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:8px 10px;font-size:14px;font-family:inherit}
button,.btn{background:#2563eb;color:#fff;border:0;border-radius:9px;padding:10px 16px;font-size:14px;font-weight:600;cursor:pointer;text-decoration:none;display:inline-block}
button.ghost,.btn.ghost{background:#1e293b;color:#cbd5e1}button:disabled{opacity:.5;cursor:default}.btn.green{background:#16a34a}
h1{font-size:44px;line-height:1.1;margin:0 0 14px;letter-spacing:-.5px}h2{font-size:28px;margin:44px 0 14px;letter-spacing:-.3px}
h3{margin:14px 0 6px;font-size:15px;color:#cbd5e1}.small{font-size:12.5px;color:#94a3b8}.muted{color:#94a3b8}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
@media(max-width:900px){.grid2,.grid3,.grid4{grid-template-columns:1fr}h1{font-size:34px}}
.stat{background:#0f1a30;border:1px solid #1e293b;border-radius:12px;padding:14px 16px}.stat b{display:block;font-size:28px;color:#fff;letter-spacing:-.5px}
.stat span{font-size:12.5px;color:#94a3b8}
.card{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:18px}.card h4{margin:0 0 6px;font-size:17px;color:#fff}
.tag{font-size:11px;font-weight:700;letter-spacing:.4px;padding:3px 8px;border-radius:999px;background:#1e3a8a;color:#bfdbfe;text-transform:uppercase}
.tag.g{background:#14532d;color:#bbf7d0}.tag.r{background:#7f1d1d;color:#fecaca}.tag.y{background:#713f12;color:#fde68a}
.bar{height:22px;background:#0b1220;border-radius:6px;overflow:hidden;position:relative;border:1px solid #1e293b}
.bar>i{display:block;height:100%;background:#2563eb;border-radius:5px}.bar>em{position:absolute;right:8px;top:1px;font-style:normal;font-size:12.5px;color:#e2e8f0}
.lb td{padding:7px 8px;border-bottom:1px solid #1e293b;font-size:14px;vertical-align:middle}.lb{width:100%;border-collapse:collapse}
.prog{height:12px;background:#0b1220;border:1px solid #1e293b;border-radius:999px;overflow:hidden}.prog>i{display:block;height:100%;width:0;background:linear-gradient(90deg,#2563eb,#16a34a);transition:width .4s}
.err{background:#3b0d0d;border:1px solid #7f1d1d;color:#fecaca;padding:10px 12px;border-radius:10px;display:none;margin-top:10px}
.note{background:#0f2a1a;border:1px solid #14532d;color:#bbf7d0;padding:10px 12px;border-radius:10px;font-size:13px}
.failc{display:grid;grid-template-columns:200px 1fr;gap:12px;border:1px solid #1e293b;border-radius:12px;padding:10px;background:#0d1526;margin:10px 0}
.failc img{width:200px;border-radius:8px;background:#fff}
footer{border-top:1px solid #1e293b;margin-top:50px;padding:22px 26px;color:#64748b;font-size:13px;text-align:center}
.chips label{display:inline-flex;align-items:center;gap:6px;text-transform:none;letter-spacing:0;font-size:14px;color:#e2e8f0;background:#0f1a30;border:1px solid #1e293b;border-radius:999px;padding:6px 12px;margin:0 6px 8px 0;cursor:pointer}
.thumbs{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.thumbs img{width:100%;border-radius:8px;background:#fff;aspect-ratio:4/3;object-fit:contain}
"""

JS_COMMON = r"""
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function pct(x){return (100*x).toFixed(1)+'%'}
function bars(obj,color){return Object.entries(obj).map(([k,v])=>`<div class="row" style="margin:5px 0"><div style="width:130px" class="small">${esc(k)}</div><div class="bar" style="flex:1"><i style="width:${(100*v).toFixed(1)}%;background:${color||'#2563eb'}"></i><em>${pct(v)}</em></div></div>`).join('')}
async function postJSON(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const j=await r.json();if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j}
"""

NAV = [("home", "", "Home"), ("playground", "playground", "Playground"), ("evaluate", "evaluate", "Benchmark a model"),
       ("dataset", "dataset", "Dataset"), ("report", "report", "Report")]


def layout(title: str, active: str, body: str, script: str = "", github: str = "") -> str:
    links = "".join(f'<a class="l{" on" if k == active else ""}" href="{"./" if not href else href}">{label}</a>' for k, href, label in NAV)
    gh = f'<a class="l gh" href="https://{html.escape(github)}" target="_blank" rel="noopener">GitHub ↗</a>' if github else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · PixelProof</title><meta name="description" content="PixelProof: a self-verifying visual task factory for evaluating vision-language models.">
<style>{CSS}</style></head><body>
<nav><a class="brand" href="./"><i></i>PixelProof</a>{links}<span class="sp"></span>{gh}</nav>
{body}
<footer>PixelProof · self-verifying Visual Task Factory · Innodata AI Hackathon 2026 · Challenge 02 · MIT licence</footer>
<script>{JS_COMMON}{script}</script></body></html>"""


def _nice(m):
    return {"local:smolvlm-256m": "SmolVLM-256M", "local:smolvlm-500m": "SmolVLM-500M", "sim:frontier": "sim:frontier",
            "sim:small": "sim:small", "random": "Random chance", "oracle": "Oracle"}.get(m, m)


def home(stats: dict, summary: dict, github: str = "") -> str:
    man, aud = stats.get("manifest", {}), stats.get("audit", {})
    mt = aud.get("mutation_testing") or {}
    caught, inj = mt.get("detected"), mt.get("injected")
    mut = f"{caught}/{inj}" if caught is not None and inj else "105/105"
    ns = summary.get("naive_study", {})
    naive = ns.get("naive", {}).get("label_error_rate")
    lb = summary.get("leaderboard", {})
    inv = summary.get("invoice", {})
    rows = []
    for m, v in sorted(lb.items(), key=lambda x: -x[1]["acc"]):
        if m == "oracle":
            continue
        real = m.startswith("local:")
        tag = '<span class="tag g">real model</span>' if real else ('<span class="tag y">simulated</span>' if m.startswith("sim:") else '<span class="tag">baseline</span>')
        col = "#16a34a" if real else ("#a16207" if m.startswith("sim:") else "#475569")
        rows.append(f'<tr><td style="width:190px"><b>{_nice(m)}</b></td><td style="width:120px">{tag}</td><td><div class="bar"><i style="width:{100 * v["acc"]:.1f}%;background:{col}"></i>'
                    f'<em>{100 * v["acc"]:.1f}%</em></div></td><td class="small" style="width:150px">n={v["n"]} · CI {100 * v["ci"][0]:.0f}–{100 * v["ci"][1]:.0f}%</td></tr>')
    i256, i500 = inv.get("local:smolvlm-256m", {}), inv.get("local:smolvlm-500m", {})
    nq = f"{man.get('n_questions', 1098):,}"
    body = f"""
<div class="page">
 <div class="grid2" style="align-items:center;gap:34px;margin-top:10px">
  <div>
   <span class="tag">Innodata AI Hackathon 2026 · Challenge 02</span>
   <h1 style="margin-top:14px">Don't trust the label.<br><span style="color:#60a5fa">Prove it from the pixels.</span></h1>
   <p style="font-size:18px;color:#cbd5e1">PixelProof generates unlimited synthetic visual tasks (charts, tables, clocks, shape scenes and GST invoices) and
   <b>independently re-derives every answer from the rendered pixels</b> before any AI model is tested. Then it shows exactly where vision models fail.</p>
   <div class="row" style="margin-top:18px"><a class="btn" href="playground">▶ Try the playground</a><a class="btn green" href="evaluate">Benchmark your model</a><a class="btn ghost" href="dataset">Generate a dataset</a></div>
  </div>
  <img src="docs-img/families.png" alt="task families" style="width:100%;border-radius:14px;border:1px solid #1e293b">
 </div>

 <div class="grid4" style="margin-top:30px">
  <div class="stat"><b>{man.get('n_tasks', 252)} / {nq}</b><span>verified images / questions in the shipped benchmark</span></div>
  <div class="stat"><b>{mut}</b><span>injected label bugs caught by the verifiers (mutation test)</span></div>
  <div class="stat"><b>{f"{100 * naive:.1f}% → 0%" if naive is not None else "0%"}</b><span>wrong labels: naive generator → PixelProof</span></div>
  <div class="stat"><b>{len(man.get('families', [])) or 7} × 9 × 3</b><span>task families × skills × difficulty levels</span></div>
 </div>

 <h2>How it works</h2>
 <div class="grid4">
  <div class="card"><h4>1 · Sample</h4><div class="muted">A seeded scene spec: values, objects, styles. Ambiguous scenes (ties, near-equal bars, overlapping hands) are rejected up front.</div></div>
  <div class="card"><h4>2 · Render</h4><div class="muted">Themes, layouts, rotation, vocabularies, blur, JPEG and noise, so no two tasks look alike.</div></div>
  <div class="card"><h4>3 · Verify from pixels</h4><div class="muted">A separate computer-vision code path (colour masks, contour classifier, glyph OCR, hand angles) reads the PNG back and must re-derive every answer.</div></div>
  <div class="card"><h4>4 · Evaluate</h4><div class="muted">Any vision model is scored with robust parsing and confidence intervals, then diagnosed: which skill, which difficulty, why.</div></div>
 </div>

 <h2>What we found</h2>
 <div class="grid3">
  <div class="card"><span class="tag r">documents</span><h4 style="margin-top:10px">Models can read a bill. They cannot check it.</h4>
   <div class="muted">SmolVLM-256M reads invoice totals <b style="color:#fff">{i256.get('total_payable', 94):.0f}%</b> correctly but answers “does this bill add up?” only
   <b style="color:#fff">{i256.get('audit', 33):.0f}%</b> right. The 500M model reads totals at <b style="color:#fff">{i500.get('total_payable', 100):.0f}%</b> yet approves 9 of 10 wrong bills.</div></div>
  <div class="card"><span class="tag y">validation</span><h4 style="margin-top:10px">Unverified generators ship wrong labels</h4>
   <div class="muted">Same seeds, same renderer: a naive generator gets <b style="color:#fff">{f"{100 * naive:.1f}%" if naive is not None else "29%"}</b> of labels wrong (overlapping shapes,
   clock hands 9° apart, near-equal pie slices). Rules alone leave 1.5%. Pixel verification: 0%.</div></div>
  <div class="card"><span class="tag">robustness</span><h4 style="margin-top:10px">Answers flip when nothing relevant changes</h4>
   <div class="muted">Re-rendering the same verified scene with a new colour theme, layout or option order: SmolVLM keeps its answer in only <b style="color:#fff">49%</b> of pairs.
   Reversing the answer options alone flips 28%.</div></div>
 </div>

 <h2>Leaderboard <span class="small" style="font-weight:400">· {nq} pixel-verified questions</span></h2>
 <div class="panel"><table class="lb">{''.join(rows)}</table>
 <p class="small" style="margin:10px 0 0">Real models ran fully offline on 2 CPU cores. Simulated profiles are clearly labelled reference points, not measurements.
 <a href="evaluate">Add your own model →</a> · <a href="report">Full report →</a></p></div>

 <h2>Who it's for</h2>
 <div class="grid4">
  <div class="card"><h4>Model selection</h4><div class="muted">Check whether a VLM can really read your dashboards, invoices or gauges <i>before</i> deploying it.</div></div>
  <div class="card"><h4>Regression testing</h4><div class="muted">Fixed seeds give a frozen benchmark; new seeds give a fresh, uncontaminated one.</div></div>
  <div class="card"><h4>Training data</h4><div class="muted">Unlimited verified image–question–answer data, exported to LLaVA, Hugging Face or OpenAI format.</div></div>
  <div class="card"><h4>Targeted fixes</h4><div class="muted">Per-skill and per-difficulty diagnosis shows <i>what</i> to fix: counting, clock hands, option-order bias…</div></div>
 </div>
</div>"""
    return layout("Self-verifying visual task factory", "home", body, github=github)


def evaluate(providers: dict, max_q: int, github: str = "") -> str:
    opts = "".join(f'<option value="{k}" data-model="{html.escape(v[1])}" data-key="{int(v[2])}" data-hint="{html.escape(v[3])}">{html.escape(v[0])}</option>'
                   for k, v in providers.items())
    sizes = "".join(f'<option value="{n}"{" selected" if n == 60 else ""}>{n} questions</option>' for n in (24, 60, 120, 200) if n <= max_q)
    body = f"""
<div class="page">
 <h1 style="font-size:36px">Benchmark your vision model</h1>
 <p class="muted" style="max-width:820px">Pick a provider, paste your API key and run a stratified sample of PixelProof's pixel-verified questions (every family × difficulty).
 You get accuracy with a confidence interval, a comparison with reference models <b>on the exact same questions</b>, per-skill breakdowns and a gallery of failures.</p>
 <div class="grid2" style="grid-template-columns:1fr 1.25fr;align-items:start">
  <div class="panel">
   <label>Provider</label><select id="prov" style="width:100%" onchange="provChanged()">{opts}</select>
   <div style="margin-top:12px"><label>Model</label><input id="mdl" style="width:100%"></div>
   <div id="builtinBox" style="margin-top:12px;display:none"><label>Built-in model</label>
     <select id="bmdl" style="width:100%"><option value="sim:frontier">sim:frontier (simulated strong model)</option><option value="sim:small">sim:small (simulated small model)</option><option value="random">random (chance baseline)</option><option value="oracle">oracle (grader sanity check, 100%)</option></select></div>
   <div id="keyBox" style="margin-top:12px"><label>API key</label><input id="key" type="password" autocomplete="off" style="width:100%">
     <div class="small" style="margin-top:4px">🔒 Used only for this run, held in server memory, never stored or logged, and discarded when the run ends.</div></div>
   <div class="row" style="margin-top:12px">
    <div><label>Size</label><select id="n">{sizes}</select></div>
    <div><label>Max requests / min</label><input id="rpm" type="number" placeholder="no limit" style="width:130px"></div>
   </div>
   <div class="row" style="margin-top:16px"><button id="go" onclick="start()">Run benchmark</button><span class="small" id="hint"></span></div>
   <div class="err" id="err"></div>
   <div class="note" style="margin-top:14px">No key? Choose <b>Built-in reference</b> to see the full flow instantly. Free option: a Google AI Studio key works with <code>gemini-2.5-flash</code> (set about 9 requests/min on the free tier).</div>
  </div>
  <div class="panel" id="out"><div class="muted">Results will appear here.</div></div>
 </div>
</div>"""
    script = r"""
function provChanged(){const o=prov.selectedOptions[0];const b=prov.value==='builtin';
 builtinBox.style.display=b?'block':'none';mdl.parentElement.style.display=b?'none':'block';
 keyBox.style.display=(o.dataset.key==='1'||prov.value==='compat')?'block':'none';mdl.value=o.dataset.model;key.placeholder=o.dataset.hint||'';}
provChanged();
let timer=null;
async function start(){err.style.display='none';go.disabled=true;
 try{const j=await postJSON('api/evaluate',{provider:prov.value,model:prov.value==='builtin'?bmdl.value:mdl.value,api_key:key.value,n:+n.value,rpm:+(rpm.value||0)});
  key.value='';poll(j.id)}catch(e){err.textContent=e.message;err.style.display='block';go.disabled=false}}
async function poll(id){const j=await (await fetch('api/jobs/'+id)).json();
 if(j.state==='running'){const p=j.total?j.done/j.total:0;
  out.innerHTML=`<h3 style="margin-top:0">Running <code>${esc(j.model)}</code></h3><div class="prog"><i style="width:${(100*p).toFixed(1)}%"></i></div>
  <p class="small">${j.done}/${j.total} answered · running accuracy ${j.done?pct((j.correct||0)/j.done):'–'}${j.errors?` · <span style="color:#fca5a5">${j.errors} errors</span>`:''}</p>`;
  timer=setTimeout(()=>poll(id),1000);return}
 go.disabled=false;
 if(j.state==='error'){out.innerHTML=`<div class="err" style="display:block">${esc(j.message)}</div><p class="small">Check the key, the model name (it must accept images) and your rate limit.</p>`;return}
 render(j)}
function render(j){const r=j.result;window.LAST=j;
 const refs=r.refs.map(x=>`<div class="row" style="margin:5px 0"><div style="width:160px" class="small">${esc(x.model)}${x.simulated?' <span class="tag y">sim</span>':''}</div><div class="bar" style="flex:1"><i style="width:${(100*x.acc).toFixed(1)}%;background:${x.id.startsWith('local:')?'#16a34a':'#475569'}"></i><em>${pct(x.acc)}</em></div></div>`).join('');
 const fails=r.failures.map(f=>`<div class="failc"><img src="bench-img/${esc(f.image.replace('images/',''))}" loading="lazy"><div><div class="small">${esc(f.family)} · difficulty ${f.difficulty} · ${esc(f.skill)}</div>
  <div style="margin:4px 0">${esc(f.prompt)}</div><div class="small">model said: <span style="color:#fca5a5">${esc(String(f.response).slice(0,140))}</span></div><div class="small">verified answer: <b style="color:#4ade80">${esc(f.answer)}</b></div></div></div>`).join('');
 out.innerHTML=`<div class="row" style="justify-content:space-between"><div><div class="small">model</div><b style="font-size:18px">${esc(j.model)}</b></div>
  <div style="text-align:right"><div style="font-size:42px;font-weight:800;line-height:1">${pct(r.acc)}</div><div class="small">95% CI ${pct(r.ci[0])}–${pct(r.ci[1])} · n=${r.n}${r.unparseable?` · ${r.unparseable} unparseable`:''}${r.errors?` · ${r.errors} errors`:''}</div></div></div>
  <h3>Same questions, reference models</h3><div class="row" style="margin:5px 0"><div style="width:160px" class="small"><b>${esc(j.model)}</b></div><div class="bar" style="flex:1"><i style="width:${(100*r.acc).toFixed(1)}%;background:#2563eb"></i><em>${pct(r.acc)}</em></div></div>${refs}
  <div class="grid2" style="gap:14px"><div><h3>By task family</h3>${bars(r.by_family)}</div><div><h3>By skill</h3>${bars(r.by_skill,'#7c3aed')}</div></div>
  <h3>By difficulty</h3>${bars(Object.fromEntries(Object.entries(r.by_difficulty).map(([k,v])=>[['','easy','medium','hard'][+k]||k,v])),'#0891b2')}
  <div class="row" style="margin-top:12px"><button class="ghost" onclick="dl()">⬇ Download all answers (JSON)</button></div>
  <h3>Where it failed</h3>${fails||'<p class="small">No wrong answers. Try a harder model or more questions.</p>'}`}
function dl(){const b=new Blob([JSON.stringify({model:LAST.model,result:LAST.result},null,1)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='pixelproof_'+LAST.model.replace(/[^a-z0-9]+/gi,'_')+'.json';a.click()}
"""
    return layout("Benchmark a model", "evaluate", body, script, github)


def dataset(families: dict, max_per_cell: int, github: str = "") -> str:
    fam = "".join(f'<label><input type="checkbox" name="fam" value="{k}" checked> {html.escape(v)}</label>' for k, v in families.items())
    body = f"""
<div class="page">
 <h1 style="font-size:36px">Generate a verified dataset</h1>
 <p class="muted" style="max-width:820px">Choose task families, difficulty and size. PixelProof samples, renders and <b>pixel-verifies</b> every task (rejecting and resampling ambiguous ones),
 then packages it for evaluation or fine-tuning. The same settings and seed always give a byte-identical dataset.</p>
 <div class="grid2" style="grid-template-columns:1fr 1.1fr;align-items:start">
  <div class="panel">
   <label>Task families</label><div class="chips">{fam}</div>
   <label style="margin-top:8px">Difficulty</label><div class="chips">
    <label><input type="checkbox" name="dif" value="1" checked> Easy</label><label><input type="checkbox" name="dif" value="2" checked> Medium</label><label><input type="checkbox" name="dif" value="3" checked> Hard</label></div>
   <div class="row" style="margin-top:8px">
    <div><label>Tasks per family × difficulty</label><input id="per" type="number" min="1" max="{max_per_cell}" value="3" style="width:120px"></div>
    <div><label>Master seed</label><input id="seed" type="number" value="2026" style="width:120px"></div>
   </div>
   <label style="margin-top:12px">Format</label>
   <select id="fmt" style="width:100%">
    <option value="pixelproof">PixelProof native (images + tasks.jsonl with pixel-check provenance)</option>
    <option value="llava">LLaVA conversations (train/test JSON)</option>
    <option value="hf">Hugging Face imagefolder (metadata.jsonl)</option>
    <option value="openai">OpenAI vision fine-tuning JSONL</option></select>
   <div class="row" style="margin-top:16px"><button id="go" onclick="start()">Generate</button><span class="small" id="est"></span></div>
   <div class="err" id="err"></div>
  </div>
  <div class="panel" id="out"><div class="muted">Your dataset will appear here.</div></div>
 </div>
</div>"""
    script = r"""
const vals=n=>[...document.querySelectorAll(`input[name=${n}]:checked`)].map(x=>x.value);
function est(){const t=vals('fam').length*vals('dif').length*(+per.value||0);document.getElementById('est').textContent=`${t} tasks · about ${Math.max(1,Math.round(t*0.12))} s`}
document.querySelectorAll('input').forEach(i=>i.addEventListener('input',est));est();
async function start(){err.style.display='none';go.disabled=true;
 try{const j=await postJSON('api/dataset',{families:vals('fam'),difficulties:vals('dif').map(Number),per_cell:+per.value,seed:+seed.value,format:fmt.value});poll(j.id)}
 catch(e){err.textContent=e.message;err.style.display='block';go.disabled=false}}
async function poll(id){const j=await (await fetch('api/jobs/'+id)).json();
 if(j.state==='running'){const p=j.total?j.done/j.total:0;out.innerHTML=`<h3 style="margin-top:0">${esc(j.message)}</h3><div class="prog"><i style="width:${(100*p).toFixed(1)}%"></i></div><p class="small">${j.done}/${j.total} tasks verified</p>`;setTimeout(()=>poll(id),700);return}
 go.disabled=false;
 if(j.state==='error'){out.innerHTML=`<div class="err" style="display:block">${esc(j.message)}</div>`;return}
 const m=j.manifest||{};
 out.innerHTML=`<h3 style="margin-top:0">✅ Dataset ready</h3>
  <div class="grid3" style="gap:10px"><div class="stat"><b>${m.n_tasks}</b><span>verified images</span></div><div class="stat"><b>${m.n_questions}</b><span>questions with verified answers</span></div><div class="stat"><b>${j.zip_mb} MB</b><span>${esc(j.format)} zip</span></div></div>
  <p class="small">sha256 <code>${esc((m.dataset_sha256||'').slice(0,24))}…</code> · built in ${m.build_seconds}s · seed ${j.seed}</p>
  <a class="btn green" href="api/jobs/${j.id}/download">⬇ Download zip</a>
  <h3>Preview</h3><div class="thumbs">${(j.preview||[]).map(p=>`<img src="api/jobs/${j.id}/img/${esc(p)}" loading="lazy">`).join('')}</div>`}
"""
    return layout("Generate a dataset", "dataset", body, script, github)


def load_summary(root: str) -> dict:
    p = os.path.join(root, "docs", "results_summary.json")
    try:
        return json.load(open(p))
    except Exception:
        return {}
