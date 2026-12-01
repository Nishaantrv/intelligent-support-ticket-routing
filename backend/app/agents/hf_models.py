"""
Real Local Hugging Face Multi-Model AI Engine with Auto-RAM Hardware Profiles.

Automatically selects the optimal 4-model local Hugging Face ensemble for the host laptop:
  * LITE Profile (auto on <= 12 GB RAM laptops like Intel i5-1035G1 / 8 GB RAM):
      1. cross-encoder/nli-MiniLM2-L6-H768              (INT8 Zero-Shot NLI Classifier)
      2. bhadresh-savani/distilbert-base-uncased-emotion (INT8 6-Emotion Analyzer)
      3. sentence-transformers/all-MiniLM-L6-v2          (85 MB 384-d Neural RAG Embedder)
      4. google/flan-t5-small                            (INT8 Local Seq2Seq Instruction LLM)
  * FULL Profile (16 GB+ RAM / GPU):
      1. valhalla/distilbart-mnli-12-3
      2. j-hartmann/emotion-english-distilroberta-base
      3. BAAI/bge-small-en-v1.5
      4. Qwen/Qwen2.5-0.5B-Instruct
"""

from __future__ import annotations

import gc
import os
import threading
import time
import warnings
from typing import Any

from app.config import get_settings


CATEGORY_LABELS = [
    "Billing & Payments",
    "Technical Support",
    "Account & Access",
    "Security & Compliance",
    "Feature Request & Feedback",
]

CATEGORY_HYPOTHESES = {
    "Billing & Payments": "billing, invoice, refund, duplicate charge, or payment failure",
    "Technical Support": "software bug, technical error, 502 server outage, API failure, or slow performance",
    "Account & Access": "password reset, login issue, account lockout, SSO, MFA, or user permissions",
    "Security & Compliance": "cybersecurity breach, unauthorized hacking, leaked API key, vulnerability, or GDPR legal notice",
    "Feature Request & Feedback": "new feature request, product suggestion, or user interface enhancement",
}

SUBCATEGORY_MAP: dict[str, list[str]] = {
    "Billing & Payments": [
        "Refund Request",
        "Invoice & Receipts",
        "Payment Failure",
        "Subscription & Plan Change",
    ],
    "Technical Support": [
        "Platform Outage / Bug",
        "API & Integration",
        "Performance & Latency",
        "Data Sync & Export",
    ],
    "Account & Access": [
        "Login & Password Reset",
        "SSO & MFA",
        "Permissions & RBAC",
        "Account Deletion",
    ],
    "Security & Compliance": [
        "Suspected Breach / Unauthorized Access",
        "Vulnerability Report",
        "GDPR / Legal Request",
        "Abuse / Phishing",
    ],
    "Feature Request & Feedback": [
        "New Feature",
        "UX Improvement",
        "Enterprise Custom Request",
    ],
}


def _apply_int8_quantization(model):
    """Apply PyTorch CPU dynamic INT8 quantization to cut RAM ~50% and accelerate Intel CPUs."""
    try:
        import torch

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            q_model = torch.ao.quantization.quantize_dynamic(
                model,
                {torch.nn.Linear},
                dtype=torch.qint8,
            )
        del model
        gc.collect()
        return q_model
    except Exception:
        return model


class LocalHFModelHub:
    """Thread-safe lazy loader and inference hub for all 4 local Hugging Face AI models."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._classifier = None
        self._emotion = None
        self._embedder = None
        self._llm = None
        self._device_info: dict[str, Any] | None = None
        self._load_times: dict[str, float] = {}
        self._last_latency_ms: dict[str, float] = {}
        self._errors: dict[str, str] = {}
        self._threads_configured = False

    def _configure_cpu_threads(self) -> None:
        if self._threads_configured:
            return
        try:
            import torch

            if not torch.cuda.is_available():
                cores = os.cpu_count() or 4
                # Leave headroom so Windows UI & browser stay responsive on 4-core i5 laptops
                target = max(2, min(4, cores // 2))
                torch.set_num_threads(target)
        except Exception:
            pass
        self._threads_configured = True

    def get_profile(self) -> str:
        return get_settings().resolve_profile()

    def is_lite(self) -> bool:
        return self.get_profile() == "lite"

    def get_device_info(self) -> dict[str, Any]:
        ram_total_gb = 0.0
        ram_avail_gb = 0.0
        process_ram_mb = 0.0
        try:
            import psutil

            vm = psutil.virtual_memory()
            ram_total_gb = round(vm.total / (1024**3), 1)
            ram_avail_gb = round(vm.available / (1024**3), 1)
            process_ram_mb = round(psutil.Process().memory_info().rss / (1024**2), 1)
        except Exception:
            pass

        if self._device_info is None:
            try:
                import torch

                if torch.cuda.is_available():
                    gpu_name = torch.cuda.get_device_name(0)
                    vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 1)
                    self._device_info = {
                        "accelerator": "cuda",
                        "device_index": 0,
                        "device_label": f"{gpu_name} ({vram_gb} GB VRAM)",
                        "torch_version": torch.__version__,
                    }
                else:
                    self._device_info = {
                        "accelerator": "cpu",
                        "device_index": -1,
                        "device_label": "Local CPU (PyTorch INT8)" if self.is_lite() else "Local CPU (PyTorch)",
                        "torch_version": torch.__version__,
                    }
            except Exception as exc:
                self._device_info = {
                    "accelerator": "unavailable",
                    "device_index": -1,
                    "device_label": f"Unavailable ({exc})",
                    "torch_version": "none",
                }

        return {
            **self._device_info,
            "profile": self.get_profile(),
            "quantized_int8": self.is_lite() and self._device_info["accelerator"] == "cpu",
            "ram_total_gb": ram_total_gb,
            "ram_available_gb": ram_avail_gb,
            "process_ram_mb": process_ram_mb,
        }

    def is_available(self) -> bool:
        settings = get_settings()
        if settings.llm_provider.strip().lower() != "local_hf":
            return False
        return self.get_device_info()["accelerator"] in ("cuda", "cpu")

    def _ensure_classifier(self):
        if self._classifier is not None:
            return self._classifier
        with self._lock:
            if self._classifier is not None:
                return self._classifier
            self._configure_cpu_threads()
            model_id = get_settings().active_hf_models()["classifier"]
            t0 = time.perf_counter()

            # Lite mode: reuse 85 MB all-MiniLM-L6-v2 bi-encoder for zero-extra-RAM neural semantic classification!
            if self.is_lite() and model_id == get_settings().active_hf_models()["embedder"]:
                import numpy as np

                embedder = self._ensure_embedder()
                cat_texts = [f"{c}: {CATEGORY_HYPOTHESES[c]}" for c in CATEGORY_LABELS]
                cat_vecs = np.asarray(embedder.encode(cat_texts, normalize_embeddings=True, show_progress_bar=False))
                sub_vecs: dict[str, Any] = {}
                for cat, subs in SUBCATEGORY_MAP.items():
                    sub_texts = [f"{cat} — {s}" for s in subs]
                    sub_vecs[cat] = np.asarray(
                        embedder.encode(sub_texts, normalize_embeddings=True, show_progress_bar=False)
                    )
                self._classifier = ("biencoder", cat_vecs, sub_vecs, model_id)
                self._load_times["classifier"] = round(time.perf_counter() - t0, 2)
                return self._classifier

            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(model_id)
            model = AutoModelForSequenceClassification.from_pretrained(model_id, low_cpu_mem_usage=True)
            model.eval()

            id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
            entail_idx = next((idx for idx, lbl in id2label.items() if "entail" in lbl and "not" not in lbl), 0)

            if self.get_device_info()["accelerator"] == "cuda":
                model = model.to("cuda")
            elif self.is_lite():
                model = _apply_int8_quantization(model)

            self._classifier = ("nli", tokenizer, model, entail_idx, id2label, model_id)
            self._load_times["classifier"] = round(time.perf_counter() - t0, 2)
            return self._classifier

    def _ensure_emotion(self):
        if self._emotion is not None:
            return self._emotion
        with self._lock:
            if self._emotion is not None:
                return self._emotion
            self._configure_cpu_threads()
            model_id = get_settings().active_hf_models()["emotion"]
            t0 = time.perf_counter()
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(model_id)
            model = AutoModelForSequenceClassification.from_pretrained(model_id, low_cpu_mem_usage=True)
            model.eval()
            id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}

            if self.get_device_info()["accelerator"] == "cuda":
                model = model.to("cuda")
            elif self.is_lite():
                model = _apply_int8_quantization(model)

            self._emotion = (tokenizer, model, id2label, model_id)
            self._load_times["emotion"] = round(time.perf_counter() - t0, 2)
            return self._emotion

    def _ensure_embedder(self):
        if self._embedder is not None:
            return self._embedder
        with self._lock:
            if self._embedder is not None:
                return self._embedder
            self._configure_cpu_threads()
            model_id = get_settings().active_hf_models()["embedder"]
            t0 = time.perf_counter()
            from sentence_transformers import SentenceTransformer

            dev = "cuda" if self.get_device_info()["accelerator"] == "cuda" else "cpu"
            self._embedder = SentenceTransformer(model_id, device=dev)
            self._load_times["embedder"] = round(time.perf_counter() - t0, 2)
            return self._embedder

    def _ensure_llm(self):
        if self._llm is not None:
            return self._llm
        with self._lock:
            if self._llm is not None:
                return self._llm
            self._configure_cpu_threads()
            model_id = get_settings().active_hf_models()["llm"]
            t0 = time.perf_counter()
            import torch
            from transformers import AutoModelForCausalLM, AutoModelForSeq2SeqLM, AutoTokenizer

            use_cuda = self.get_device_info()["accelerator"] == "cuda"
            is_seq2seq = "t5" in model_id.lower()
            tokenizer = AutoTokenizer.from_pretrained(model_id)

            if is_seq2seq:
                model = AutoModelForSeq2SeqLM.from_pretrained(model_id, low_cpu_mem_usage=True)
                model.eval()
                if use_cuda:
                    model = model.to("cuda")
                elif self.is_lite():
                    model = _apply_int8_quantization(model)
                kind = "seq2seq"
            else:
                dtype = torch.float16 if use_cuda else torch.float32
                model = AutoModelForCausalLM.from_pretrained(
                    model_id,
                    dtype=dtype,
                    low_cpu_mem_usage=True,
                )
                model.eval()
                if use_cuda:
                    model = model.to("cuda")
                elif self.is_lite():
                    model = _apply_int8_quantization(model)
                kind = "causal"

            self._llm = (tokenizer, model, kind, model_id)
            self._load_times["llm"] = round(time.perf_counter() - t0, 2)
            return self._llm

    def warmup_all(self) -> dict[str, Any]:
        """Download (if needed) and load all 4 local Hugging Face models into memory."""
        if not self.is_available():
            return {"status": "skipped", "reason": "local_hf not active or torch unavailable"}
        for name, loader in [
            ("classifier", self._ensure_classifier),
            ("emotion", self._ensure_emotion),
            ("embedder", self._ensure_embedder),
            ("llm", self._ensure_llm),
        ]:
            try:
                loader()
                self._errors.pop(name, None)
            except Exception as exc:
                self._errors[name] = str(exc)
        gc.collect()
        return self.get_status()

    def _score_nli_batch(self, premise: str, hypotheses: list[str]) -> list[float]:
        import torch

        _mode, tokenizer, model, entail_idx, id2label, _model_id = self._ensure_classifier()
        max_len = 256 if self.is_lite() else 384
        premises = [premise[:800]] * len(hypotheses)
        encoded = tokenizer(
            premises,
            hypotheses,
            padding=True,
            truncation=True,
            max_length=max_len,
            return_tensors="pt",
        )
        if self.get_device_info()["accelerator"] == "cuda":
            encoded = {k: v.to("cuda") for k, v in encoded.items()}

        with torch.no_grad():
            logits = model(**encoded).logits
            if len(id2label) == 3 and "contradiction" in id2label.values():
                contra_idx = next(idx for idx, lbl in id2label.items() if lbl == "contradiction")
                pair_logits = logits[:, [contra_idx, entail_idx]]
                probs = torch.softmax(pair_logits, dim=-1)[:, 1]
            else:
                probs = torch.softmax(logits, dim=-1)[:, entail_idx]
        return [float(p) for p in probs.cpu().tolist()]

    def classify_ticket(self, text: str) -> dict[str, Any]:
        """Run neural classification (MiniLM bi-encoder in Lite mode, DistilBART NLI in Full mode)."""
        t0 = time.perf_counter()
        clf_state = self._ensure_classifier()

        if clf_state[0] == "biencoder":
            import numpy as np

            _, cat_vecs, sub_vecs, model_id = clf_state
            embedder = self._ensure_embedder()
            q_vec = np.asarray(embedder.encode([text[:800]], normalize_embeddings=True, show_progress_bar=False)[0])
            raw_sims = (cat_vecs @ q_vec).astype(float)
            # Temperature-scaled softmax over cosine similarities for calibrated probabilities
            exp_s = np.exp((raw_sims - np.max(raw_sims)) * 9.0)
            probs = exp_s / np.sum(exp_s)

            ranked_idx = np.argsort(-probs)
            cat_scores = {CATEGORY_LABELS[i]: round(float(probs[i]), 4) for i in ranked_idx}
            top_i = int(ranked_idx[0])
            second_i = int(ranked_idx[1])
            top_category = CATEGORY_LABELS[top_i]
            top_sim = float(raw_sims[top_i])
            margin = float(probs[top_i] - probs[second_i])

            # Low absolute similarity => vague/ambiguous ticket -> lower confidence so HITL triggers
            if top_sim < 0.24:
                confidence = round(max(0.42, top_sim * 2.2), 3)
            else:
                confidence = round(min(0.96, max(float(probs[top_i]), 0.55 + top_sim * 0.55)), 3)

            sub_candidates = SUBCATEGORY_MAP.get(top_category, ["General"])
            s_sims = (sub_vecs[top_category] @ q_vec).astype(float)
            best_sub_idx = int(np.argmax(s_sims))
            top_sub = sub_candidates[best_sub_idx]
            sub_score = round(max(0.0, min(1.0, float(s_sims[best_sub_idx]))), 4)
        else:
            model_id = clf_state[5]
            hypotheses = [
                f"This customer support ticket is about {CATEGORY_HYPOTHESES[c]}." for c in CATEGORY_LABELS
            ]
            entail_probs = self._score_nli_batch(text, hypotheses)
            raw_scores = dict(zip(CATEGORY_LABELS, entail_probs))
            ranked_cats = sorted(raw_scores.items(), key=lambda x: x[1], reverse=True)
            top_category, top_raw = ranked_cats[0]
            second_raw = ranked_cats[1][1] if len(ranked_cats) > 1 else 0.0

            total_raw = sum(raw_scores.values()) or 1.0
            cat_scores = {k: round(v / total_raw, 4) for k, v in ranked_cats}
            norm_top = top_raw / total_raw
            margin = top_raw - second_raw
            if margin >= 0.18:
                confidence = round(min(0.97, max(top_raw, norm_top)), 3)
            else:
                confidence = round(min(0.75, max(0.35, 0.5 * top_raw + 0.5 * norm_top)), 3)

            sub_candidates = SUBCATEGORY_MAP.get(top_category, ["General"])
            sub_hyps = [f"Specifically, the customer issue is {sub}." for sub in sub_candidates]
            sub_probs = self._score_nli_batch(text, sub_hyps)
            best_sub_idx = max(range(len(sub_candidates)), key=lambda i: sub_probs[i])
            top_sub = sub_candidates[best_sub_idx]
            sub_score = round(sub_probs[best_sub_idx], 4)

        self._last_latency_ms["classifier"] = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "category": top_category,
            "sub_category": top_sub,
            "confidence": confidence,
            "margin": round(margin, 3),
            "sub_confidence": sub_score,
            "category_scores": cat_scores,
            "model": model_id,
            "latency_ms": self._last_latency_ms["classifier"],
        }

    def analyze_emotion(self, text: str) -> dict[str, Any]:
        """Run local Transformer Emotion model for deep sentiment & urgency detection."""
        import torch

        t0 = time.perf_counter()
        tokenizer, model, id2label, model_id = self._ensure_emotion()
        encoded = tokenizer(
            text[:800],
            truncation=True,
            max_length=256 if self.is_lite() else 512,
            return_tensors="pt",
        )
        if self.get_device_info()["accelerator"] == "cuda":
            encoded = {k: v.to("cuda") for k, v in encoded.items()}

        with torch.no_grad():
            probs = torch.softmax(model(**encoded).logits[0], dim=-1).cpu().tolist()

        scores = {id2label[i]: round(float(p), 4) for i, p in enumerate(probs)}
        top_emotion = max(scores, key=scores.get)
        anger_score = scores.get("anger", 0.0) + scores.get("disgust", 0.0) * 0.6
        fear_sad_score = scores.get("fear", 0.0) + scores.get("sadness", 0.0)
        joy_score = scores.get("joy", 0.0) + scores.get("love", 0.0)

        if anger_score >= 0.45:
            sentiment = "Angry / Urgent"
        elif anger_score >= 0.25 or fear_sad_score >= 0.55:
            sentiment = "Frustrated"
        elif joy_score >= 0.55:
            sentiment = "Positive"
        else:
            sentiment = "Neutral"

        self._last_latency_ms["emotion"] = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "top_emotion": top_emotion,
            "sentiment": sentiment,
            "emotion_scores": scores,
            "model": model_id,
            "latency_ms": self._last_latency_ms["emotion"],
        }

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized 384-dim semantic vectors using local SentenceTransformer."""
        t0 = time.perf_counter()
        model = self._ensure_embedder()
        vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        self._last_latency_ms["embedder"] = round((time.perf_counter() - t0) * 1000, 1)
        return [v.tolist() for v in vecs]

    def generate_text(self, system_prompt: str, user_prompt: str, max_new_tokens: int = 120) -> str:
        """Generate plain-English explanations & grounded customer replies using local HF LLM."""
        import torch

        t0 = time.perf_counter()
        tokenizer, model, kind, _model_id = self._ensure_llm()
        token_budget = min(max_new_tokens, 96) if self.is_lite() else max_new_tokens

        if kind == "seq2seq":
            prompt_text = f"{system_prompt}\n\n{user_prompt}"
            inputs = tokenizer(prompt_text, return_tensors="pt", truncation=True, max_length=512)
            if self.get_device_info()["accelerator"] == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}
            with torch.no_grad():
                generated = model.generate(
                    **inputs,
                    max_new_tokens=token_budget,
                    do_sample=False,
                    repetition_penalty=1.15,
                )
            text = tokenizer.decode(generated[0], skip_special_tokens=True).strip()
        else:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            prompt_text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
            inputs = tokenizer([prompt_text], return_tensors="pt")
            if self.get_device_info()["accelerator"] == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}
            with torch.no_grad():
                generated = model.generate(
                    **inputs,
                    max_new_tokens=token_budget,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            new_tokens = generated[0][inputs["input_ids"].shape[1]:]
            text = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

        self._last_latency_ms["llm"] = round((time.perf_counter() - t0) * 1000, 1)

        # On 8 GB laptops under heavy multitasking, release LLM weights when free RAM dips below 2.2 GB
        if self.is_lite():
            try:
                import psutil

                if psutil.virtual_memory().available / (1024**3) < 2.2:
                    self._llm = None
                    gc.collect()
            except Exception:
                pass

        return text

    def get_status(self) -> dict[str, Any]:
        settings = get_settings()
        active = settings.active_hf_models()
        dev = self.get_device_info()
        lite = self.is_lite()
        return {
            "provider": settings.llm_provider,
            "profile": dev["profile"],
            "device": dev,
            "models": [
                {
                    "key": "classifier",
                    "name": "all-MiniLM-L6-v2 Neural Classifier (Shared)" if lite else "DistilBART-MNLI Zero-Shot Classifier",
                    "hf_id": active["classifier"],
                    "role": "Classifies support category & sub-category with calibrated neural probabilities",
                    "loaded": self._classifier is not None,
                    "load_time_s": self._load_times.get("classifier"),
                    "last_latency_ms": self._last_latency_ms.get("classifier"),
                    "error": self._errors.get("classifier"),
                },
                {
                    "key": "emotion",
                    "name": "DistilRoBERTa 7-Emotion Analyzer (INT8)" if lite else "DistilRoBERTa 7-Emotion Analyzer",
                    "hf_id": active["emotion"],
                    "role": "Detects anger, fear, sadness, joy & surprise for urgency and churn risk",
                    "loaded": self._emotion is not None,
                    "load_time_s": self._load_times.get("emotion"),
                    "last_latency_ms": self._last_latency_ms.get("emotion"),
                    "error": self._errors.get("emotion"),
                },
                {
                    "key": "embedder",
                    "name": "all-MiniLM-L6-v2 Neural Retriever (85 MB)" if lite else "BAAI BGE-Small v1.5 Neural Retriever",
                    "hf_id": active["embedder"],
                    "role": "Generates 384-d semantic vectors for Knowledge Base & HITL Feedback RAG",
                    "loaded": self._embedder is not None,
                    "load_time_s": self._load_times.get("embedder"),
                    "last_latency_ms": self._last_latency_ms.get("embedder"),
                    "error": self._errors.get("embedder"),
                },
                {
                    "key": "llm",
                    "name": "SmolLM2-135M Instruct LLM (INT8)" if lite else "Qwen 2.5 Instruct Generative LLM",
                    "hf_id": active["llm"],
                    "role": "Writes plain-English AI explanations, grounded KB replies & engineer briefs",
                    "loaded": self._llm is not None,
                    "load_time_s": self._load_times.get("llm"),
                    "last_latency_ms": self._last_latency_ms.get("llm"),
                    "error": self._errors.get("llm"),
                },
            ],
        }


_hf_hub: LocalHFModelHub | None = None


def get_hf_hub() -> LocalHFModelHub:
    global _hf_hub
    if _hf_hub is None:
        _hf_hub = LocalHFModelHub()
    return _hf_hub
