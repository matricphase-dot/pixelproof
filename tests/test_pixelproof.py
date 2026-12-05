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
