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
