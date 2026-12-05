"""Core data model for PixelProof.

A *Task* is one synthetic image plus several *Questions* about it. Every question carries a
canonical answer that is computed from the scene specification (the "truth"), and the whole
task must also pass an independent pixel-level *Verification* before it is admitted into a
benchmark.
"""
from __future__ import annotations

import hashlib
import io
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Optional

import numpy as np
from PIL import Image

SKILLS = {
    "counting": "Count objects that meet a condition",
    "comparison": "Compare quantities or find extremes",
    "value_reading": "Read a precise value off a chart",
    "ocr_lookup": "Read text/numbers from a rendered table",
    "spatial": "Reason about relative positions",
    "existence": "Detect presence/absence (hallucination probe)",
    "temporal": "Read time from an analog clock",
    "reasoning": "Multi-step arithmetic over visual facts",
    "trend": "Identify direction of change",
}

DIFFICULTY_NAMES = {1: "easy", 2: "medium", 3: "hard"}

# NAIVE = True switches off every ambiguity guard (overlap / occlusion / near-tie / tiny-slice rules).
# Used only by `pixelproof naive-study` to measure how many labels an *unguarded, unverified*
# generator would get wrong. Never enabled when building benchmarks.
NAIVE = False


def g(x):
    """Ambiguity margin: x normally, 0 in NAIVE mode."""
    return 0 if NAIVE else x


def stable_seed(*parts: Any) -> int:
    """Deterministic 63-bit seed derived from arbitrary parts (independent of PYTHONHASHSEED)."""
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:8], "big") & ((1 << 63) - 1)


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    # fixed compression level + no metadata -> byte-identical output for identical pixels
    img.save(buf, format="PNG", optimize=False, compress_level=6)
    return buf.getvalue()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@dataclass
class Question:
    template: str                 # template id, e.g. "count_color"
    skill: str                    # one of SKILLS
    prompt: str                   # natural-language question shown to the model
    answer: Any                   # canonical ground-truth answer
    answer_type: str              # int | float | choice | yesno | time
    choices: Optional[list] = None
    tolerance: float = 0.0        # abs tolerance (float) or minutes (time)
    aliases: dict = field(default_factory=dict)   # alias -> canonical choice
    params: dict = field(default_factory=dict)    # structured slots used by verifiers
    qid: str = ""

    def full_prompt(self) -> str:
        fmt = {
            "int": "Answer with a single integer.",
            "float": "Answer with a single number.",
            "choice": "Answer with exactly one of: " + ", ".join(map(str, self.choices or [])) + ".",
            "yesno": "Answer with yes or no.",
            "time": "Answer in H:MM format (12-hour clock).",
        }[self.answer_type]
        return f"{self.prompt}\n{fmt} Respond with only the final answer."


@dataclass
class Check:
    """One independent verification check (pixel evidence vs. claimed truth)."""
    name: str
    passed: bool
    detail: str = ""

    def __post_init__(self):
        self.passed = bool(self.passed)


@dataclass
class Task:
    task_id: str
    family: str
    difficulty: int
    seed: int
    scene: dict
    questions: list
    meta: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)
    attempts: int = 1
    rejections: list = field(default_factory=list)
    image: Optional[Image.Image] = None
    image_sha256: str = ""

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    def to_record(self) -> dict:
        d = {
            "task_id": self.task_id,
            "family": self.family,
            "difficulty": self.difficulty,
            "seed": self.seed,
            "scene": self.scene,
            "questions": [asdict(q) for q in self.questions],
            "checks": [asdict(c) for c in self.checks],
            "verified": self.verified,
            "attempts": self.attempts,
            "rejections": self.rejections,
            "image_sha256": self.image_sha256,
        }
        return json.loads(json.dumps(d, default=_json_default))


def _json_default(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


class Reject(Exception):
    """Raised by a generator when a sampled scene would yield ambiguous/unverifiable questions."""


class Generator:
    """Base class. Subclasses implement sample -> render -> questions -> verify.

    `verify` must derive its evidence from the rendered *pixels* (plus layout calibration such
    as the plot rectangle), never from the answers themselves.
    """

    family: str = "base"
    description: str = ""

    def sample(self, rng: np.random.Generator, difficulty: int) -> dict:
        raise NotImplementedError

    def render(self, scene: dict, rng: np.random.Generator, difficulty: int):
        """Return (PIL.Image, meta dict)."""
        raise NotImplementedError

    def questions(self, scene: dict, rng: np.random.Generator, difficulty: int) -> list:
        raise NotImplementedError

    def verify(self, img: Image.Image, scene: dict, meta: dict, questions: list) -> list:
        raise NotImplementedError


REGISTRY: dict[str, Generator] = {}


def register(cls: Callable):
    inst = cls()
    REGISTRY[inst.family] = inst
    return cls
