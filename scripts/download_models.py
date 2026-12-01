"""Pre-download and verify all 4 local Hugging Face AI models into local cache."""

from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.hf_models import get_hf_hub


SAMPLES = [
    "Forgot password and cannot log in to my account",
    "Production checkout failing with 502 Bad Gateway",
    "Double charged $2,400 on invoice INV-88421 refund needed",
    "Suspected unauthorized breach and leaked API key",
    "Feature request: please add dark mode to the dashboard",
]


def main() -> int:
    hub = get_hf_hub()
    dev = hub.get_device_info()
    print(f"Accelerator: {dev['device_label']} (PyTorch {dev['torch_version']})")
    t0 = time.perf_counter()
    status = hub.warmup_all()
    elapsed = round(time.perf_counter() - t0, 1)

    for m in status.get("models", []):
        state = "LOADED" if m["loaded"] else f"ERROR: {m['error']}"
        print(f"  - {m['name']} ({m['hf_id']}): {state} [{m['load_time_s']}s]")

    print(f"\nWarmup finished in {elapsed}s. Running 5-ticket live neural verification:")
    for text in SAMPLES:
        clf = hub.classify_ticket(text)
        emo = hub.analyze_emotion(text)
        print(
            f"  * {text[:44]:<44} => {clf['category']} / {clf['sub_category']} "
            f"({clf['confidence']:.0%}, {clf['latency_ms']}ms) | {emo['top_emotion']} -> {emo['sentiment']}"
        )

    emb = hub.embed_texts([SAMPLES[1]])
    reply = hub.generate_text(
        "Explain in 1 short, clear sentence what the customer needs.",
        SAMPLES[1],
        max_new_tokens=45,
    )
    dev = hub.get_device_info()
    print(f"Profile: {dev['profile'].upper()} | Accelerator: {dev['device_label']} | Process RAM: {dev['process_ram_mb']} MB")
    print(f"\n  Embedder dim  : {len(emb[0])}")
    print(f"  Local LLM     : {reply}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
