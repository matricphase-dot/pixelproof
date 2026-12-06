import json
import os

import pytest

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

from pixelproof.core import REGISTRY  # noqa: E402
from pixelproof.factory import build_benchmark, generate_task  # noqa: E402
from pixelproof.grading import grade  # noqa: E402
from pixelproof.mutation import run_mutation_tests  # noqa: E402

FAMILIES = sorted(REGISTRY)


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("difficulty", [1, 2, 3])
def test_tasks_are_verified_and_reproducible(family, difficulty):
    for seed in range(3):
        a = generate_task(family, difficulty, seed)
        b = generate_task(family, difficulty, seed)
        assert a.verified, [c for c in a.checks if not c.passed]
        assert a.image_sha256 == b.image_sha256
        assert [q.answer for q in a.questions] == [q.answer for q in b.questions]
        assert len(a.questions) >= 2


@pytest.mark.parametrize("family", FAMILIES)
def test_seeds_produce_variation(family):
    shas = {generate_task(family, 2, s).image_sha256 for s in range(8)}
    assert len(shas) == 8


def test_verifiers_catch_injected_errors():
    r = run_mutation_tests(per_family=3)
    assert r["detection_rate"] == 1.0, r


def Q(at, ans, **kw):
    return {"answer_type": at, "answer": ans, **kw}


@pytest.mark.parametrize("q,resp,ok", [
    (Q("int", 5), "There are 5 red circles.", True),
    (Q("int", 5), "five", True),
    (Q("int", 5), "**Answer: 6**", False),
    (Q("float", 120, tolerance=8), "about 115", True),
    (Q("float", 120, tolerance=8), "1,000", False),
    (Q("time", "3:05", tolerance=0), "3:05 PM", True),
    (Q("time", "12:00", tolerance=0), "12 o'clock", True),
    (Q("time", "3:15", tolerance=0), "quarter past three", True),
    (Q("time", "11:59", tolerance=2), "12:01", True),
    (Q("choice", "Mango", choices=["Apple", "Mango"]), "mango.", True),
    (Q("choice", "Mango", choices=["Apple", "Mango"]), "The answer is Apple", False),
    (Q("choice", "left", choices=["left", "right"]), "It is to the left of it", True),
    (Q("yesno", "no", choices=["yes", "no"]), "No, there isn't.", True),
    (Q("choice", "purple", choices=["purple", "red"], aliases={"violet": "purple"}), "violet", True),
])
def test_grader(q, resp, ok):
    assert grade(q, resp)["correct"] is ok


def test_unparseable_is_flagged():
    assert grade(Q("int", 3), "I cannot tell")["status"] == "unparseable"


def test_benchmark_build_and_oracle(tmp_path):
    from pixelproof.evaluate import load_runs, run_eval, summarize
    m = build_benchmark(str(tmp_path), n_per_cell=1, progress=False)
    assert m["n_tasks"] == len(FAMILIES) * 3
    run_eval(str(tmp_path), "oracle", quiet=True)
    s = summarize(load_runs(str(tmp_path))["oracle"]["records"])
    assert s["acc"] == 1.0


def test_probes_variants_verified_and_analyzable(tmp_path):
    from pixelproof.evaluate import run_eval
    from pixelproof.probes import analyze_probes, build_probes
    m = build_probes(str(tmp_path), per_family=1, difficulties=(1,), sweep_max=3, sweep_reps=1)
    assert m["stats"]["base"] == len(FAMILIES)
    assert not any(k.startswith("rejected") for k in m["stats"]), m["stats"]
    run_eval(str(tmp_path), "oracle", quiet=True)
    res = analyze_probes(str(tmp_path))["oracle"]
    assert res["invariance_consistency"] == 1.0          # a perfect model is perfectly invariant
    assert all(v["flip_rate"] == 0 for v in res["variants"].values())
    assert res["counting_curve"][3]["acc"] == 1.0


def test_diagnose_classifies_clock_hand_swap(tmp_path):
    import json
    from pixelproof.diagnose import diagnose
    (tmp_path / "runs" / "m").mkdir(parents=True)
    q = {"qid": "c1", "answer_type": "time", "answer": "3:40", "tolerance": 0, "skill": "temporal", "template": "read_time"}
    (tmp_path / "questions.jsonl").write_text(json.dumps(q) + "\n")
    rec = {"qid": "c1", "task_id": "t", "family": "clock", "difficulty": 1, "skill": "temporal", "template": "read_time",
           "answer": "3:40", "response": "8:15", "correct": False, "status": "wrong", "parsed": "8:15"}
    (tmp_path / "runs" / "m" / "responses.jsonl").write_text(json.dumps(rec) + "\n")
    (tmp_path / "runs" / "m" / "model.json").write_text(json.dumps({"model": "m", "kind": "api"}))
    assert diagnose(str(tmp_path))["m"]["clock"]["hand_swap"] == 1


# ---------------------------------------------------------------- v2: invoices, naive study, export, prompt probes
def test_receipt_audit_label_matches_pixel_arithmetic():
    from pixelproof.factory import generate_task
    seen = set()
    for i in range(16):
        t = generate_task("receipt", 2 + i % 2, 500 + i)
        assert t.verified
        audit = [q for q in t.questions if q.template == "audit"][0]
        assert audit.answer == ("yes" if t.scene["error"] is None else "no")
        seen.add(audit.answer)
    assert seen == {"yes", "no"}                      # both verdicts occur


def test_receipt_verifier_catches_wrong_total():
    import copy
    import numpy as np
    from pixelproof.core import REGISTRY
    from pixelproof.factory import generate_task
    gen = REGISTRY["receipt"]
    t = generate_task("receipt", 2, 4242)
    bad = copy.deepcopy(t.scene)
    bad["total"] = round(bad["total"] + 1.0, 2)
    img, meta = gen.render(bad, np.random.default_rng(0), 2)
    assert not all(c.passed for c in gen.verify(img, t.scene, meta, t.questions))


def test_naive_mode_is_off_by_default_and_restored():
    from pixelproof import core
    from pixelproof.naive import _one
    assert core.NAIVE is False
    _one("shapes", 3, 0, naive=True)
    assert core.NAIVE is False


def test_naive_generator_produces_label_errors_that_guards_prevent(tmp_path):
    from pixelproof.naive import run_naive_study
    r = run_naive_study(str(tmp_path), per_cell=3, families=["shapes", "pie"], difficulties=(3,))
    assert r["pipelines"]["naive"]["label_error_rate"] > r["pipelines"]["guarded"]["label_error_rate"]


def test_export_llava_and_hf(tmp_path):
    import json
    from pixelproof.evaluate import run_eval  # noqa: F401
    from pixelproof.export import export
    from pixelproof.factory import build_benchmark
    b = tmp_path / "b"
    build_benchmark(str(b), n_per_cell=1, families=["bars", "receipt"], difficulties=(1,), progress=False)
    info = export(str(b), str(tmp_path / "llava"), "llava")
    recs = json.load(open(tmp_path / "llava" / "train.json")) + json.load(open(tmp_path / "llava" / "test.json"))
    assert len(recs) == info["train"] + info["test"] > 0
    assert recs[0]["conversations"][0]["value"].startswith("<image>")
    export(str(b), str(tmp_path / "hf"), "hf")
    assert (tmp_path / "hf" / "train" / "metadata.jsonl").exists()


def test_prompt_probes_keep_answers_and_pair_with_base(tmp_path):
    import json
    from pixelproof.probes import build_probes
    build_probes(str(tmp_path), per_family=1, difficulties=(1,), sweep_max=1, sweep_reps=1)
    qs = [json.loads(l) for l in open(tmp_path / "questions.jsonl")]
    base = {q["base_q"]: q for q in qs if q["variant"] == "base"}
    rev = [q for q in qs if q["variant"] == "options_reversed"]
    assert rev
    for q in rev:
        b = base[q["base_q"]]
        assert q["answer"] == b["answer"] and q["choices"] == list(reversed(b["choices"]))


# ----------------------------------------------------------------------------- web product
def _wait_job(client, jid, timeout=60):
    import time as _t
    t0 = _t.time()
    while _t.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{jid}").get_json()
        if j["state"] != "running":
            return j
        _t.sleep(0.3)
    raise AssertionError("job did not finish")


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    from pixelproof.factory import build_benchmark
    from pixelproof.webapp import create_app
    d = str(tmp_path_factory.mktemp("webbench"))
    build_benchmark(d, n_per_cell=1, progress=False)
    return create_app(d).test_client()


def test_web_pages_and_health(web):
    for p in ["/", "/playground", "/evaluate", "/dataset", "/healthz"]:
        assert web.get(p).status_code == 200, p
    assert web.get("/healthz").get_json()["ok"] is True


def test_web_evaluate_builtin_and_key_validation(web):
    r = web.post("/api/evaluate", json={"provider": "openai", "model": "gpt-4o-mini"})
    assert r.status_code == 400 and "API key" in r.get_json()["error"]
    r = web.post("/api/evaluate", json={"provider": "builtin", "model": "oracle", "n": 12})
    assert r.status_code == 200
    j = _wait_job(web, r.get_json()["id"])
    assert j["state"] == "done" and j["result"]["acc"] == 1.0 and j["result"]["n"] == 12


def test_web_key_never_returned(web, monkeypatch):
    import pixelproof.models as M
    monkeypatch.setattr(M.OpenAICompatModel, "answer", lambda self, q, p: "42")
    r = web.post("/api/evaluate", json={"provider": "openai", "model": "x", "api_key": "sk-SECRET-123", "n": 6})
    jid = r.get_json()["id"]
    j = _wait_job(web, jid)
    assert "sk-SECRET-123" not in json.dumps(j) and "sk-SECRET-123" not in r.get_data(as_text=True)
    from pixelproof import service
    assert "sk-SECRET-123" not in json.dumps(service.public(service.get(jid)), default=str)


def test_web_dataset_generation_download(web):
    import io as _io
    import zipfile as _zf
    r = web.post("/api/dataset", json={"families": ["bars", "receipt"], "difficulties": [2], "per_cell": 2, "seed": 5, "format": "llava"})
    j = _wait_job(web, r.get_json()["id"])
    assert j["state"] == "done" and j["manifest"]["n_tasks"] == 4
    z = _zf.ZipFile(_io.BytesIO(web.get(f"/api/jobs/{j['id']}/download").data))
    names = z.namelist()
    assert any(n.endswith("train.json") for n in names) and any(n.endswith(".png") for n in names)


def test_every_module_imports():
    """Catches syntax that only newer Pythons accept (the Docker image runs 3.11)."""
    import importlib
    import pkgutil
    import pixelproof
    skip = {"pixelproof.local_vlm", "pixelproof.__main__"}   # optional heavy deps; __main__ runs the CLI
    names = [m.name for m in pkgutil.walk_packages(pixelproof.__path__, "pixelproof.") if m.name not in skip]
    for name in names:
        importlib.import_module(name)
    assert len(names) >= 15
