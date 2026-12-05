"""Interactive playground: generate any task live, inspect pixel checks, play "human vs AI", ask a model."""
from __future__ import annotations

import base64
import io
import os
import tempfile
from dataclasses import asdict

from flask import Flask, jsonify, request, send_file

from .core import REGISTRY, SKILLS
from .factory import generate_task
from .grading import grade
from .models import PRESETS, load_model  # noqa: F401

PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PixelProof Playground</title><style>
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;background:#0b1220;color:#e2e8f0}
header{padding:18px 28px;display:flex;align-items:center;gap:14px;border-bottom:1px solid #1e293b;background:#0f172a}
header h1{font-size:20px;margin:0}header .tag{font-size:12px;color:#93c5fd;background:#1e3a8a;padding:3px 9px;border-radius:999px}
header a{margin-left:auto;color:#93c5fd;font-size:14px;text-decoration:none;border:1px solid #334155;padding:7px 12px;border-radius:8px}
.wrap{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:20px;padding:20px 28px;max-width:1500px;margin:0 auto}
@media(max-width:1000px){.wrap{grid-template-columns:1fr}}
.panel{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:16px}
.controls{display:flex;flex-wrap:wrap;gap:10px;align-items:end;margin-bottom:14px}
label{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:#94a3b8;display:block;margin-bottom:4px}
select,input{background:#0b1220;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:8px 10px;font-size:14px}
button{background:#2563eb;color:#fff;border:0;border-radius:8px;padding:9px 14px;font-size:14px;font-weight:600;cursor:pointer}
button.ghost{background:#1e293b;color:#cbd5e1}button:disabled{opacity:.5}
#img{width:100%;border-radius:10px;background:#fff;display:block;min-height:200px}
.q{border:1px solid #1e293b;border-radius:10px;padding:10px 12px;margin:8px 0;background:#0d1526}
.q .p{font-size:14.5px;margin-bottom:6px}.q .meta{font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:.4px}
.q input{width:150px;padding:6px 8px}.ans{font-weight:700;color:#4ade80}.wrong{color:#f87171;font-weight:700}
.chk{font-size:12.5px;margin:4px 0;font-family:ui-monospace,Menlo,monospace}.pass{color:#4ade80}.fail{color:#f87171}
.score{font-size:15px;margin:8px 0;padding:8px 12px;border-radius:8px;background:#0b2a1a;color:#86efac;display:none}
h3{margin:14px 0 6px;font-size:14px;color:#cbd5e1}.small{font-size:12px;color:#94a3b8}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
</style></head><body>
<header><h1>PixelProof Playground</h1><span class="tag">self-verifying visual task factory</span><a href="report" target="_blank">Open benchmark report ↗</a></header>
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
<script>
let T=null;
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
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
</script></body></html>"""


def _available_models():
    out = []
    for p, (_, env) in PRESETS.items():
        if env and os.environ.get(env):
            default = {"gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini", "openrouter": "qwen/qwen2.5-vl-72b-instruct",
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


def _model(spec):
    if spec not in _MODELS:
        _MODELS[spec] = load_model(spec)
    return _MODELS[spec]


def create_app(bench_dir: str = "bench") -> Flask:
    app = Flask(__name__)
    fams = "".join(f'<option value="{f}">{f} — {REGISTRY[f].description.split(" probing")[0]}</option>' for f in sorted(REGISTRY))
    models = "".join(f'<option value="{m}">{m}{" (simulated)" if m.startswith("sim:") else ""}</option>' for m in _available_models())
    page = PAGE.replace("__FAMILIES__", fams).replace("__MODELS__", models)

    @app.get("/")
    def index():
        return page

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
        t = _task(b["family"], b["difficulty"], b["seed"])
        q = t.questions[int(b["i"])]
        qd = asdict(q) | {"full_prompt": q.full_prompt(), "family": t.family, "difficulty": t.difficulty}
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            t.image.save(fh, format="PNG")
            path = fh.name
        try:
            resp = _model(b["model"]).answer(qd, path)
            g = grade(qd, resp)
            return jsonify({"response": resp, **g})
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
