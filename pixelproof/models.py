"""Model adapters.

Real models (need an API key or a local server):
  gemini:<model>       Google Gemini via its OpenAI-compatible endpoint   (GEMINI_API_KEY)  - has a free tier
  openai:<model>       OpenAI                                            (OPENAI_API_KEY)
  openrouter:<model>   OpenRouter (Qwen-VL, Llama-Vision, Pixtral, ...)  (OPENROUTER_API_KEY)
  groq:<model>         Groq, e.g. groq:meta-llama/llama-4-scout-17b-16e-instruct  (GROQ_API_KEY)
  xai:<model>          xAI Grok, e.g. xai:grok-4 / xai:grok-2-vision-1212     (XAI_API_KEY)
  together:<model>     Together AI                                       (TOGETHER_API_KEY)
  ollama:<model>       Local Ollama, e.g. ollama:qwen2.5vl:7b, ollama:llava (no key, free)
  anthropic:<model>    Anthropic Messages API                            (ANTHROPIC_API_KEY)
  compat:<model>@<url> Any OpenAI-compatible server (vLLM, LM Studio...)  (COMPAT_API_KEY optional)

Offline reference models (no network):
  oracle               returns ground truth -> sanity check of the grader (must be 100%)
  random               chance baseline (uniform over the answer space)
  sim:frontier, sim:small
                       SIMULATED models with failure modes taken from the multimodal-eval literature
                       (counting decay, hand confusion on clocks, yes-bias). They only exist to exercise
                       the pipeline + dashboard end-to-end offline; they are NOT real measurements.
"""
from __future__ import annotations

import base64
import math
import os
import random
import time

import requests

from .core import stable_seed

PRESETS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "xai": ("https://api.x.ai/v1", "XAI_API_KEY"),
    "together": ("https://api.together.xyz/v1", "TOGETHER_API_KEY"),
    "ollama": (os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/v1", None),
}

SYSTEM = "You are taking a visual question answering test. Look carefully at the image and answer exactly as instructed."


class Model:
    name = "model"
    kind = "api"           # api | baseline | simulated

    def answer(self, q: dict, image_path: str) -> str:
        raise NotImplementedError


def _b64(path: str) -> str:
    with open(path, "rb") as fh:
        return base64.b64encode(fh.read()).decode()


def _post_with_retry(url, headers, payload, timeout=120, tries=7):
    delay = 2.0
    for i in range(tries):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except requests.RequestException as e:
            if i == tries - 1:
                raise
            time.sleep(delay)
            delay *= 2
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            wait = float(r.headers.get("retry-after") or delay)
            time.sleep(min(wait, 60))
            delay = min(delay * 2, 60)
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        return r.json()
    raise RuntimeError("rate limited: retries exhausted")


class OpenAICompatModel(Model):
    def __init__(self, provider: str, model: str, base_url: str, key_env, key: str | None = None):
        self.name = f"{provider}:{model}"
        self.model, self.base_url = model, base_url.rstrip("/")
        # an explicitly passed key (web UI, kept in memory only) wins over the environment
        self.key = key or (os.environ.get(key_env, "") if key_env else os.environ.get("COMPAT_API_KEY", ""))
        if key_env and not self.key:
            raise SystemExit(f"Set {key_env} to evaluate {self.name}")

    def answer(self, q, image_path):
        payload = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 400,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _b64(image_path)}},
                    {"type": "text", "text": q["full_prompt"]},
                ]},
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        data = _post_with_retry(self.base_url + "/chat/completions", headers, payload)
        return (data["choices"][0]["message"].get("content") or "").strip()


class AnthropicModel(Model):
    def __init__(self, model: str, key: str | None = None):
        self.name = f"anthropic:{model}"
        self.model = model
        self.key = key or os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.key:
            raise SystemExit("Set ANTHROPIC_API_KEY")

    def answer(self, q, image_path):
        payload = {"model": self.model, "max_tokens": 400, "temperature": 0, "system": SYSTEM,
                   "messages": [{"role": "user", "content": [
                       {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(image_path)}},
                       {"type": "text", "text": q["full_prompt"]}]}]}
        headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        data = _post_with_retry("https://api.anthropic.com/v1/messages", headers, payload)
        return "".join(b.get("text", "") for b in data.get("content", [])).strip()


# ----------------------------------------------------------------------------- offline models
def _fmt_answer(q, value):
    if q["answer_type"] == "float":
        if isinstance(value, (int, float)):
            return f"{value:.6f}".rstrip("0").rstrip(".")
        return str(value)
    return str(value)


class OracleModel(Model):
    name, kind = "oracle", "baseline"

    def answer(self, q, image_path):
        return f"Answer: {_fmt_answer(q, q['answer'])}"


class RandomModel(Model):
    name, kind = "random", "baseline"

    def answer(self, q, image_path):
        r = random.Random(stable_seed("random", q["qid"]))
        at = q["answer_type"]
        if at in ("choice", "yesno"):
            return str(r.choice(q.get("choices") or ["yes", "no"]))
        if at == "time":
            return f"{r.randint(1, 12)}:{r.randint(0, 59):02d}"
        if q["skill"] == "counting" or at == "int":
            return str(r.randint(0, 12 if q["skill"] == "counting" else 59))
        mag = 10 ** max(0, math.floor(math.log10(max(abs(float(q["answer"])), 1))) + 1)   # order of magnitude only
        return f"{r.uniform(0, mag):.0f}"


SIM_PROFILES = {
    # base accuracies per skill (easy), per-difficulty decay, counting decay, clock hand-swap, yes-bias
    "frontier": dict(base={"comparison": .97, "value_reading": .80, "ocr_lookup": .98, "spatial": .90, "existence": .93,
                           "temporal": .55, "reasoning": .80, "trend": .95, "counting": .95},
                     decay=.06, count_k=.045, swap=.25, yes_bias=.6),
    "small": dict(base={"comparison": .82, "value_reading": .45, "ocr_lookup": .80, "spatial": .62, "existence": .75,
                        "temporal": .15, "reasoning": .35, "trend": .80, "counting": .80},
                  decay=.12, count_k=.09, swap=.5, yes_bias=.8),
}


class SimulatedModel(Model):
    kind = "simulated"

    def __init__(self, profile: str):
        self.profile = profile
        self.p = SIM_PROFILES[profile]
        self.name = f"sim:{profile}"

    def answer(self, q, image_path):
        r = random.Random(stable_seed("sim", self.profile, q["qid"]))
        p, d, sk, at = self.p, q["difficulty"], q["skill"], q["answer_type"]
        acc = p["base"].get(sk, .7) * (1 - p["decay"] * (d - 1))
        gt = q["answer"]
        if sk == "counting":
            acc = math.exp(-p["count_k"] * max(float(gt) - 2, 0)) * (1 - p["decay"] * (d - 1) / 2)
            if r.random() < acc:
                return str(gt)
            return str(max(0, int(gt) + r.choice([-2, -1, -1, 1, 1, 2])))
        if at == "yesno":
            if r.random() < acc:
                return str(gt)
            return "yes" if r.random() < p["yes_bias"] else "no"
        if at == "time":
            h, m = map(int, str(gt).split(":"))
            if r.random() < acc:
                return str(gt)
            if r.random() < p["swap"]:                  # classic hour/minute hand confusion
                return f"{(m // 5) or 12}:{(h % 12) * 5:02d}"
            return f"{h}:{(m + r.choice([-10, -5, 5, 10, 15])) % 60:02d}"
        if at == "choice":
            if r.random() < acc:
                return str(gt)
            others = [c for c in q["choices"] if c != gt]
            return str(r.choice(others)) if others else str(gt)
        if at in ("int", "float"):
            tol = float(q.get("tolerance") or 0) or 0.5
            if r.random() < acc:
                return f"{float(gt) + r.uniform(-0.6, 0.6) * tol:.0f}" if tol >= 1 else str(gt)
            return f"{float(gt) + r.choice([-1, 1]) * r.uniform(1.3, 3.0) * max(tol, 1):.0f}"
        return str(gt)


def load_model(spec: str, api_key: str | None = None) -> Model:
    if spec == "oracle":
        return OracleModel()
    if spec == "random":
        return RandomModel()
    provider, _, model = spec.partition(":")
    if provider == "local":
        from .local_vlm import SmolVLMOnnx
        return SmolVLMOnnx(model or "smolvlm-256m")
    if provider == "sim":
        return SimulatedModel(model or "frontier")
    if provider == "anthropic":
        return AnthropicModel(model, key=api_key)
    if provider == "compat":
        model, _, url = model.rpartition("@") if "@http" in model else model.partition("@")
        return OpenAICompatModel("compat", model, url, None, key=api_key)
    if provider in PRESETS:
        url, env = PRESETS[provider]
        return OpenAICompatModel(provider, model, url, env, key=api_key)
    raise SystemExit(f"Unknown model spec '{spec}'. See pixelproof/models.py for options.")
