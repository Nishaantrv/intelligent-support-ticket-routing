"""
Real Local Hugging Face Multi-Model AI Engine.

Runs a 4-model ensemble 100% locally (automatically accelerated on CUDA GPU when available):
  1. DeBERTa-v3 NLI Zero-Shot Classifier   -> Category & Sub-category probabilities
  2. DistilRoBERTa 7-Emotion Transformer   -> Deep sentiment, anger & churn urgency
  3. BAAI BGE-Small v1.5 Sentence Model    -> Dense 384-d semantic RAG embeddings
  4. Qwen2.5-0.5B-Instruct Generative LLM  -> Plain-English explanations & grounded replies
"""

from __future__ import annotations

import threading
import time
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


class LocalHFModelHub:
    """Thread-safe lazy loader and inference hub for all 4 local Hugging Face AI models."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._classifier = None
        self._emotion = None
        self._embedder = None
        self._llm_tokenizer = None
        self._llm_model = None
        self._device_info: dict[str, Any] | None = None
        self._load_times: dict[str, float] = {}
        self._last_latency_ms: dict[str, float] = {}
        self._errors: dict[str, str] = {}

    def get_device_info(self) -> dict[str, Any]:
        if self._device_info is not None:
            return self._device_info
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
                    "device_label": "Local CPU (PyTorch)",
                    "torch_version": torch.__version__,
                }
        except Exception as exc:
            self._device_info = {
                "accelerator": "unavailable",
                "device_index": -1,
                "device_label": f"Unavailable ({exc})",
                "torch_version": "none",
            }
        return self._device_info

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
            settings = get_settings()
            t0 = time.perf_counter()
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(settings.hf_classifier_model)
            model = AutoModelForSequenceClassification.from_pretrained(settings.hf_classifier_model)
            if self.get_device_info()["accelerator"] == "cuda":
                model = model.to("cuda")
            model.eval()

            # Resolve exact entailment index from model config (avoids 2-class vs 3-class inversion)
            id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
            entail_idx = next((idx for idx, lbl in id2label.items() if lbl == "entailment"), 0)

            self._classifier = (tokenizer, model, entail_idx, id2label)
            self._load_times["classifier"] = round(time.perf_counter() - t0, 2)
            return self._classifier

    def _ensure_emotion(self):
        if self._emotion is not None:
            return self._emotion
        with self._lock:
            if self._emotion is not None:
                return self._emotion
            settings = get_settings()
            t0 = time.perf_counter()
            from transformers import pipeline

            dev = self.get_device_info()["device_index"]
            self._emotion = pipeline(
                "text-classification",
                model=settings.hf_emotion_model,
                top_k=None,
                truncation=True,
                max_length=512,
                device=dev,
            )
            self._load_times["emotion"] = round(time.perf_counter() - t0, 2)
            return self._emotion

    def _ensure_embedder(self):
        if self._embedder is not None:
            return self._embedder
        with self._lock:
            if self._embedder is not None:
                return self._embedder
            settings = get_settings()
            t0 = time.perf_counter()
            from sentence_transformers import SentenceTransformer

            dev = "cuda" if self.get_device_info()["accelerator"] == "cuda" else "cpu"
            self._embedder = SentenceTransformer(settings.hf_embedding_model, device=dev)
            self._load_times["embedder"] = round(time.perf_counter() - t0, 2)
            return self._embedder

    def _ensure_llm(self):
        if self._llm_model is not None and self._llm_tokenizer is not None:
            return self._llm_tokenizer, self._llm_model
        with self._lock:
            if self._llm_model is not None and self._llm_tokenizer is not None:
                return self._llm_tokenizer, self._llm_model
            settings = get_settings()
            t0 = time.perf_counter()
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            use_cuda = self.get_device_info()["accelerator"] == "cuda"
            dtype = torch.float16 if use_cuda else torch.float32
            tokenizer = AutoTokenizer.from_pretrained(settings.hf_llm_model)
            model = AutoModelForCausalLM.from_pretrained(
                settings.hf_llm_model,
                dtype=dtype,
            )
            if use_cuda:
                model = model.to("cuda")
            model.eval()
            self._llm_tokenizer = tokenizer
            self._llm_model = model
            self._load_times["llm"] = round(time.perf_counter() - t0, 2)
            return self._llm_tokenizer, self._llm_model

    def warmup_all(self) -> dict[str, Any]:
        """Download (if needed) and load all 4 local Hugging Face models into memory/VRAM."""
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
        return self.get_status()

    def _score_nli_batch(self, premise: str, hypotheses: list[str]) -> list[float]:
        import torch

        tokenizer, model, entail_idx, id2label = self._ensure_classifier()
        premises = [premise[:1000]] * len(hypotheses)
        encoded = tokenizer(
            premises,
            hypotheses,
            padding=True,
            truncation=True,
            max_length=384,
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
        """Run exact DeBERTa-v3 NLI entailment scoring for category & sub-category probabilities."""
        t0 = time.perf_counter()
        hypotheses = [
            f"This customer support ticket is about {CATEGORY_HYPOTHESES[c]}." for c in CATEGORY_LABELS
        ]
        entail_probs = self._score_nli_batch(text, hypotheses)
        raw_scores = dict(zip(CATEGORY_LABELS, entail_probs))
        ranked_cats = sorted(raw_scores.items(), key=lambda x: x[1], reverse=True)
        top_category, top_raw = ranked_cats[0]
        second_raw = ranked_cats[1][1] if len(ranked_cats) > 1 else 0.0

        total_raw = sum(raw_scores.values()) or 1.0
        cat_scores: dict[str, float] = {k: round(v / total_raw, 4) for k, v in ranked_cats}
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
            "margin": round(top_raw - second_raw, 3),
            "sub_confidence": sub_score,
            "category_scores": cat_scores,
            "model": get_settings().hf_classifier_model,
            "latency_ms": self._last_latency_ms["classifier"],
        }

    def analyze_emotion(self, text: str) -> dict[str, Any]:
        """Run DistilRoBERTa 7-Emotion Transformer for deep customer sentiment & escalation risk."""
        t0 = time.perf_counter()
        emo_pipe = self._ensure_emotion()
        raw = emo_pipe(text[:1000])
        items = raw[0] if isinstance(raw, list) and raw and isinstance(raw[0], list) else raw
        scores = {str(item["label"]).lower(): round(float(item["score"]), 4) for item in items}

        top_emotion = max(scores, key=scores.get)
        anger_score = scores.get("anger", 0.0) + scores.get("disgust", 0.0) * 0.6
        fear_sad_score = scores.get("fear", 0.0) + scores.get("sadness", 0.0)
        joy_score = scores.get("joy", 0.0)

        if anger_score >= 0.45:
            sentiment = "Angry / Urgent"
        elif anger_score >= 0.22 or fear_sad_score >= 0.45:
            sentiment = "Frustrated"
        elif joy_score >= 0.45:
            sentiment = "Positive"
        else:
            sentiment = "Neutral"

        self._last_latency_ms["emotion"] = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "top_emotion": top_emotion,
            "sentiment": sentiment,
            "emotion_scores": scores,
            "model": get_settings().hf_emotion_model,
            "latency_ms": self._last_latency_ms["emotion"],
        }

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized 384-dim semantic vectors using BAAI/bge-small-en-v1.5."""
        t0 = time.perf_counter()
        model = self._ensure_embedder()
        vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        self._last_latency_ms["embedder"] = round((time.perf_counter() - t0) * 1000, 1)
        return [v.tolist() for v in vecs]

    def generate_text(self, system_prompt: str, user_prompt: str, max_new_tokens: int = 180) -> str:
        """Generate plain-English explanations & grounded customer replies using local Qwen2.5-Instruct."""
        t0 = time.perf_counter()
        import torch

        tokenizer, model = self._ensure_llm()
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
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )

        new_tokens = generated[0][inputs["input_ids"].shape[1]:]
        text = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
        self._last_latency_ms["llm"] = round((time.perf_counter() - t0) * 1000, 1)
        return text

    def get_status(self) -> dict[str, Any]:
        settings = get_settings()
        dev = self.get_device_info()
        return {
            "provider": settings.llm_provider,
            "device": dev,
            "models": [
                {
                    "key": "classifier",
                    "name": "DistilBART-MNLI Zero-Shot Classifier",
                    "hf_id": settings.hf_classifier_model,
                    "role": "Classifies support category & sub-category with calibrated neural probabilities",
                    "loaded": self._classifier is not None,
                    "load_time_s": self._load_times.get("classifier"),
                    "last_latency_ms": self._last_latency_ms.get("classifier"),
                    "error": self._errors.get("classifier"),
                },
                {
                    "key": "emotion",
                    "name": "DistilRoBERTa 7-Emotion Analyzer",
                    "hf_id": settings.hf_emotion_model,
                    "role": "Detects anger, fear, frustration, neutral & joy for urgency and churn risk",
                    "loaded": self._emotion is not None,
                    "load_time_s": self._load_times.get("emotion"),
                    "last_latency_ms": self._last_latency_ms.get("emotion"),
                    "error": self._errors.get("emotion"),
                },
                {
                    "key": "embedder",
                    "name": "BAAI BGE-Small v1.5 Neural Retriever",
                    "hf_id": settings.hf_embedding_model,
                    "role": "Generates 384-d semantic vectors for ChromaDB Knowledge Base & Feedback RAG",
                    "loaded": self._embedder is not None,
                    "load_time_s": self._load_times.get("embedder"),
                    "last_latency_ms": self._last_latency_ms.get("embedder"),
                    "error": self._errors.get("embedder"),
                },
                {
                    "key": "llm",
                    "name": "Qwen 2.5 Instruct Generative LLM",
                    "hf_id": settings.hf_llm_model,
                    "role": "Writes plain-English AI explanations, grounded KB replies & engineer briefs",
                    "loaded": self._llm_model is not None,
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
