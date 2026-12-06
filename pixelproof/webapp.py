"""Interactive playground: generate any task live, inspect pixel checks, play "human vs AI", ask a model."""
from __future__ import annotations

import base64
import io
import os
import tempfile
from dataclasses import asdict

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from .core import REGISTRY, SKILLS
from .factory import generate_task
from .grading import grade
from .models import PRESETS, load_model  # noqa: F401
from . import service, web_pages

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PLAY_CSS = r"""
.wrap{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:20px;padding:20px 28px;max-width:1500px;margin:0 auto}
@media(max-width:1000px){.wrap{grid-template-columns:1fr}}
.controls{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin-bottom:14px}
#img{width:100%;border-radius:10px;background:#fff;display:block;min-height:200px}
.q{border:1px solid #1e293b;border-radius:10px;padding:10px 12px;margin:8px 0;background:#0d1526}
.q .p{font-size:14.5px;margin-bottom:6px}.q .meta{font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.4px}
.q input{width:150px;padding:6px 8px}.ans{font-weight:700;color:#4ade80}.wrong{color:#f87171;font-weight:700}
.chk{font-size:12.5px;margin:4px 0;font-family:ui-monospace,Menlo,monospace}.pass{color:#4ade80}.fail{color:#f87171}
.score{font-size:15px;margin:8px 0;padding:8px 12px;border-radius:8px;background:#0b2a1a;color:#86efac;display:none}
"""

PLAY_BODY = r"""
<div class="wrap">
 <div class="panel">
  <div class="controls">
   <div><label>Task family</label><select id="family">__FAMILIES__</select></div>
   <div><label>Difficulty</label><select id="difficulty"><option value="1">Easy</option><option value="2" selected>Medium</option><option value="3">Hard</option></select></div>
   <div><label>Seed</label><input id="seed" type="number" value="7" style="width:110px"></div>
   <button onclick="gen()">Generate</button><button class="ghost" onclick="rnd()">🎲 Random</button>
  </div>
  <img id="img" alt="task image">
  <div class="small" id="info" style="margin-top:8px"></div>
 </div>
 <div class="panel">
  <div class="row"><b style="font-size:16px">Questions</b><span class="small">Answer them yourself, then reveal the truth. Can you beat the AI?</span></div>
  <div id="qs"></div>
  <div class="row"><button onclick="check()">Check my answers</button><button class="ghost" onclick="reveal()">Reveal ground truth</button>
   <select id="model">__MODELS__</select><button class="ghost" id="askbtn" onclick="ask()">Ask model</button></div>
  <div class="score" id="score"></div>
  <h3>Independent pixel verification</h3><div id="checks"></div>
  <h3>Generation log</h3><div id="rej" class="small"></div>
 </div>
</div>
"""

PLAY_SCRIPT = r"""
let T=null;
async function gen(){
 const f=family.value,d=difficulty.value,s=seed.value;
 const r=await fetch(`api/task?family=${f}&difficulty=${d}&seed=${s}`);T=await r.json();
 img.src='data:image/png;base64,'+T.image;
 info.innerHTML=`task <code>${T.task_id}</code> · ${T.width}×${T.height}px · sha256 ${T.image_sha256.slice(0,16)}… · accepted after ${T.attempts} attempt(s)`;
 qs.innerHTML=T.questions.map((q,i)=>`<div class="q"><div class="meta">${q.skill.replace('_',' ')} · ${q.template}</div><div class="p">${esc(q.prompt)}</div>
 <div class="row"><input id="u${i}" placeholder="your answer"> <span id="r${i}"></span> <span id="m${i}" class="small"></span></div></div>`).join('');
 checks.innerHTML=T.checks.map(c=>`<div class="chk"><span class="${c.passed?'pass':'fail'}">${c.passed?'✔ PASS':'✘ FAIL'}</span> ${c.name} <span class="small">— ${esc(c.detail)}</span></div>`).join('');
 rej.innerHTML=T.rejections.length?T.rejections.map(esc).join('<br>')+'<br>→ resampled until every check passed':'accepted on first attempt (no ambiguity, all pixel checks passed)';
 score.style.display='none';
}
function rnd(){seed.value=Math.floor(Math.random()*1e6);gen()}
async function check(){let ok=0;for(let i=0;i<T.questions.length;i++){const v=document.getElementById('u'+i).value;
 const r=await (await fetch('api/grade',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:T.questions[i],response:v})})).json();
 document.getElementById('r'+i).innerHTML=r.correct?'<span class="ans">✔ correct</span>':`<span class="wrong">✘</span> truth: <span class="ans">${esc(T.questions[i].answer)}</span>`;ok+=r.correct}
 score.style.display='block';score.textContent=`You scored ${ok}/${T.questions.length}`}
function reveal(){T.questions.forEach((q,i)=>document.getElementById('r'+i).innerHTML=`truth: <span class="ans">${esc(q.answer)}</span>${q.tolerance>=1?' (±'+q.tolerance+')':''}`)}
async function ask(){askbtn.disabled=true;askbtn.textContent='Asking…';let ok=0;
 for(let i=0;i<T.questions.length;i++){document.getElementById('m'+i).textContent='…';
  const r=await (await fetch('api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:model.value,family:T.family,difficulty:T.difficulty,seed:T.seed,i})})).json();
  document.getElementById('m'+i).innerHTML=r.error?`<span class="wrong">${esc(r.error)}</span>`:`🤖 ${esc(r.response).slice(0,60)} ${r.correct?'<span class="ans">✔</span>':'<span class="wrong">✘</span>'}`;ok+=!!r.correct}
 askbtn.disabled=false;askbtn.textContent='Ask model';score.style.display='block';score.textContent=`${model.value} scored ${ok}/${T.questions.length}`}
gen();
"""



def _available_models():
    out = []
    for p, (_, env) in PRESETS.items():
        if env and os.environ.get(env):
            default = os.environ.get(f"PIXELPROOF_{p.upper()}_MODEL") or {
                "gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini", "openrouter": "qwen/qwen2.5-vl-72b-instruct", "xai": "grok-4",
                "groq": "meta-llama/llama-4-scout-17b-16e-instruct", "together": "meta-llama/Llama-4-Scout-17B-16E-Instruct"}.get(p)
            if default:
                out.append(f"{p}:{default}")
    if os.environ.get("ANTHROPIC_API_KEY"):
        out.append("anthropic:claude-sonnet-4-5")
    if os.environ.get("PIXELPROOF_LOCAL"):
        out.append("local:smolvlm-256m")
    if os.environ.get("PIXELPROOF_OLLAMA_MODEL"):
        out.append("ollama:" + os.environ["PIXELPROOF_OLLAMA_MODEL"])
    return out + ["sim:frontier", "sim:small", "random"]


_MODELS: dict = {}
_ASK_CACHE: dict = {}          # (model, family, difficulty, seed, i) -> graded answer; repeated clicks cost nothing
_ASK_CALLS: list = []          # timestamps of paid API calls (public-demo budget)
ASK_PER_HOUR = int(os.environ.get("PIXELPROOF_ASK_PER_HOUR", "120"))


def _model(spec):
    if spec not in _MODELS:
        _MODELS[spec] = load_model(spec)
    return _MODELS[spec]


def create_app(bench_dir: str = "bench") -> Flask:
    app = Flask(__name__)
    if not os.path.isabs(bench_dir) and not os.path.exists(bench_dir) and os.path.exists(os.path.join(ROOT, bench_dir)):
        bench_dir = os.path.join(ROOT, bench_dir)
    github = os.environ.get("PIXELPROOF_GITHUB", "")
    fams = "".join(f'<option value="{f}">{f} — {REGISTRY[f].description.split(" probing")[0]}</option>' for f in sorted(REGISTRY))
    models = "".join(f'<option value="{m}">{m}{" (simulated)" if m.startswith("sim:") else (" (real)" if ":" in m else "")}</option>' for m in _available_models())
    play = web_pages.layout("Playground", "playground", "<style>" + PLAY_CSS + "</style>" + PLAY_BODY.replace("__FAMILIES__", fams).replace("__MODELS__", models),
                            PLAY_SCRIPT, github)
    fam_names = {f: f"{f} · {REGISTRY[f].description.split(' probing')[0].split(' (')[0]}" for f in sorted(REGISTRY)}

    @app.get("/")
    def index():
        return web_pages.home(service.bench_stats(bench_dir), web_pages.load_summary(ROOT), github)

    @app.get("/playground")
    def playground():
        return play

    @app.get("/evaluate")
    def evaluate_page():
        return web_pages.evaluate(service.PROVIDERS, service.MAX_EVAL_Q, github)

    @app.get("/dataset")
    def dataset_page():
        return web_pages.dataset(fam_names, service.MAX_GEN_PER_CELL, github)

    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True, "families": sorted(REGISTRY), "bench": os.path.exists(os.path.join(bench_dir, "questions.jsonl"))})

    @app.post("/api/evaluate")
    def api_evaluate():
        b = request.get_json(force=True) or {}
        try:
            job = service.start_eval(bench_dir, b.get("provider", ""), b.get("model", ""), b.get("api_key", ""),
                                     int(b.get("n") or 60), float(b.get("rpm") or 0))
        except (service.JobError, ValueError) as e:
            return jsonify({"error": str(e)}), 400
        return jsonify(service.public(job))

    @app.post("/api/dataset")
    def api_dataset():
        b = request.get_json(force=True) or {}
        try:
            job = service.start_generate(b.get("families"), b.get("difficulties"), int(b.get("per_cell") or 3),
                                         int(b.get("seed") or 2026), b.get("format", "pixelproof"))
        except (service.JobError, ValueError) as e:
            return jsonify({"error": str(e)}), 400
        return jsonify(service.public(job))

    @app.get("/api/jobs/<jid>")
    def api_job(jid):
        j = service.get(jid)
        if not j:
            return jsonify({"error": "job not found or expired"}), 404
        return jsonify(service.public(j))

    @app.get("/api/jobs/<jid>/download")
    def api_job_download(jid):
        p = service.zip_path(jid)
        if not p or not os.path.exists(p):
            abort(404)
        return send_file(p, as_attachment=True, download_name=os.path.basename(p))

    @app.get("/api/jobs/<jid>/img/<name>")
    def api_job_img(jid, name):
        j = service.get(jid)
        if not j or not j.get("_dir"):
            abort(404)
        return send_from_directory(os.path.join(j["_dir"], "pixelproof_dataset", "images"), name)

    @app.get("/bench-img/<name>")
    def bench_img(name):
        return send_from_directory(os.path.abspath(os.path.join(bench_dir, "images")), name)

    @app.get("/docs-img/<name>")
    def docs_img(name):
        return send_from_directory(os.path.join(ROOT, "docs", "img"), name)

    def _task(family, difficulty, seed):
        return generate_task(family, int(difficulty), int(seed))

    @app.get("/api/task")
    def api_task():
        t = _task(request.args.get("family", "shapes"), request.args.get("difficulty", 2), request.args.get("seed", 0))
        buf = io.BytesIO()
        t.image.save(buf, format="PNG")
        return jsonify({"task_id": t.task_id, "family": t.family, "difficulty": t.difficulty, "seed": t.seed,
                        "image": base64.b64encode(buf.getvalue()).decode(), "width": t.image.width, "height": t.image.height,
                        "image_sha256": t.image_sha256, "attempts": t.attempts, "rejections": t.rejections,
                        "questions": [asdict(q) | {"full_prompt": q.full_prompt()} for q in t.questions],
                        "checks": [asdict(c) for c in t.checks], "skills": SKILLS})

    @app.post("/api/grade")
    def api_grade():
        body = request.get_json(force=True)
        return jsonify(grade(body["q"], body.get("response", "")))

    @app.post("/api/ask")
    def api_ask():
        b = request.get_json(force=True)
        if b["model"] not in _available_models():
            return jsonify({"error": "model not enabled"}), 400
        ck = (b["model"], b["family"], int(b["difficulty"]), int(b["seed"]), int(b["i"]))
        if ck in _ASK_CACHE:
            return jsonify(_ASK_CACHE[ck] | {"cached": True})
        paid = not (b["model"].startswith("sim:") or b["model"] in ("random", "oracle") or b["model"].startswith(("local:", "ollama:")))
        if paid:
            import time as _time
            now = _time.time()
            _ASK_CALLS[:] = [x for x in _ASK_CALLS if now - x < 3600]
            if len(_ASK_CALLS) >= ASK_PER_HOUR:
                return jsonify({"error": "hourly demo budget for this model reached; try a simulated model or Benchmark a model with your own key"})
            _ASK_CALLS.append(now)
        t = _task(b["family"], b["difficulty"], b["seed"])
        q = t.questions[int(b["i"])]
        qd = asdict(q) | {"full_prompt": q.full_prompt(), "family": t.family, "difficulty": t.difficulty}
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            t.image.save(fh, format="PNG")
            path = fh.name
        try:
            resp = _model(b["model"]).answer(qd, path)
            out = {"response": resp, **grade(qd, resp)}
            if len(_ASK_CACHE) < 5000:
                _ASK_CACHE[ck] = out
            return jsonify(out)
        except Exception as e:
            return jsonify({"error": str(e)[:200]})
        finally:
            os.unlink(path)

    @app.get("/report")
    def report():
        p = os.path.join(bench_dir, "report.html")
        if not os.path.exists(p):
            return "No report yet. Run: python -m pixelproof demo", 404
        return send_file(os.path.abspath(p))

    return app
