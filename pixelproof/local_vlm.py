"""Real vision-language models that run fully locally on CPU via ONNX Runtime (no API key, no GPU).

  local:smolvlm-256m   HuggingFaceTB/SmolVLM-256M-Instruct (int8 ONNX, ~260 MB)
  local:smolvlm-500m   HuggingFaceTB/SmolVLM-500M-Instruct (int8 ONNX)

Requires: pip install onnxruntime transformers huggingface_hub   (no PyTorch needed)
Image features are cached per image, so several questions about one image cost one vision pass.
"""
from __future__ import annotations

import os
import threading
from collections import OrderedDict

import numpy as np
from PIL import Image

from .models import Model

REPOS = {
    "smolvlm-256m": "HuggingFaceTB/SmolVLM-256M-Instruct",
    "smolvlm-500m": "HuggingFaceTB/SmolVLM-500M-Instruct",
}


class SmolVLMOnnx(Model):
    kind = "api"   # a real model (shown as REAL MODEL in reports)

    def __init__(self, variant: str = "smolvlm-256m", quant: str = "int8", longest_edge: int = 1024, max_new_tokens: int = 16):
        import onnxruntime as ort
        from huggingface_hub import snapshot_download
        from transformers import AutoConfig, AutoProcessor

        repo = REPOS[variant]
        self.name = f"local:{variant}"
        path = snapshot_download(repo, allow_patterns=["*.json", "*.txt", "*.jinja",
                                                       f"onnx/vision_encoder_{quant}.onnx", f"onnx/embed_tokens_{quant}.onnx",
                                                       f"onnx/decoder_model_merged_{quant}.onnx"])
        self.config = AutoConfig.from_pretrained(path)
        self.processor = AutoProcessor.from_pretrained(path)
        # cap image tiling: longest edge 1024 -> at most 2x2 tiles + global view
        self.processor.image_processor.size = {"longest_edge": longest_edge}
        so = ort.SessionOptions()
        so.intra_op_num_threads = os.cpu_count() or 2
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        so.enable_cpu_mem_arena = False          # keep peak RAM low (runs in ~1 GB)
        mk = lambda n: ort.InferenceSession(os.path.join(path, "onnx", f"{n}_{quant}.onnx"), so, providers=["CPUExecutionProvider"])
        self.vision, self.embed, self.decoder = mk("vision_encoder"), mk("embed_tokens"), mk("decoder_model_merged")
        tc = self.config.text_config
        self.kv_heads, self.head_dim, self.layers = tc.num_key_value_heads, tc.head_dim, tc.num_hidden_layers
        self.eos = tc.eos_token_id
        self.image_token_id = self.config.image_token_id
        self.max_new_tokens = max_new_tokens
        self._cache: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def _features(self, image_path, pixel_values, pixel_mask):
        if image_path in self._cache:
            self._cache.move_to_end(image_path)
            return self._cache[image_path]
        # encode tiles one at a time to bound peak memory, then concatenate
        parts = []
        for t in range(pixel_values.shape[1]):
            parts.append(self.vision.run(["image_features"], {
                "pixel_values": pixel_values[:, t:t + 1],
                "pixel_attention_mask": pixel_mask[:, t:t + 1].astype(np.bool_)})[0])
        feats = np.concatenate(parts, axis=0)
        self._cache[image_path] = feats
        if len(self._cache) > 8:
            self._cache.popitem(last=False)
        return feats

    def answer(self, q, image_path):
        with self._lock:   # ONNX sessions already use all cores; serialise requests
            img = Image.open(image_path).convert("RGB")
            messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q["full_prompt"]}]}]
            prompt = self.processor.apply_chat_template(messages, add_generation_prompt=True)
            inputs = self.processor(text=prompt, images=[img], return_tensors="np")
            input_ids = inputs["input_ids"]
            attn = inputs["attention_mask"]
            pos = np.cumsum(attn, axis=-1)
            past = {f"past_key_values.{l}.{kv}": np.zeros([1, self.kv_heads, 0, self.head_dim], dtype=np.float32)
                    for l in range(self.layers) for kv in ("key", "value")}
            feats = self._features(image_path, inputs["pixel_values"], inputs["pixel_attention_mask"])
            out = []
            first = True
            for _ in range(self.max_new_tokens):
                emb = self.embed.run(None, {"input_ids": input_ids})[0]
                if first:
                    emb[input_ids == self.image_token_id] = feats.reshape(-1, feats.shape[-1])
                    first = False
                logits, *present = self.decoder.run(None, dict(inputs_embeds=emb, attention_mask=attn, position_ids=pos, **past))
                input_ids = logits[:, -1].argmax(-1, keepdims=True)
                attn = np.concatenate([attn, np.ones_like(input_ids)], axis=-1)
                pos = pos[:, -1:] + 1
                for j, k in enumerate(past):
                    past[k] = present[j]
                tok = int(input_ids[0, 0])
                if tok == self.eos or tok in (self.processor.tokenizer.convert_tokens_to_ids("<end_of_utterance>"),):
                    break
                out.append(tok)
                txt = self.processor.tokenizer.decode(out, skip_special_tokens=True)
                if "\n" in txt and txt.strip():     # prompt asks for the answer only -> first line
                    break
            return self.processor.tokenizer.decode(out, skip_special_tokens=True).strip().split("\n")[0].strip()
