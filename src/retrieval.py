import json
import os
from pathlib import Path
from typing import Optional

import requests

from rag import augment_prompt

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "model"
LLAMA_CPP_URL = os.getenv("LLAMA_CPP_URL", "http://127.0.0.1:8080/v1/chat/completions")


def resolve_model_path() -> Optional[Path]:
    metadata_path = ROOT / "metadata.json"
    if metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            metadata = {}
        runtime_path = metadata.get("_runtime", {}).get("model_path")
        if runtime_path:
            candidate = (ROOT / runtime_path).resolve()
            if candidate.exists():
                return candidate

    if MODEL_DIR.exists():
        model_files = sorted(MODEL_DIR.glob("*.gguf"))
        if model_files:
            return model_files[0]

    return None


def generate_reply(prompt: str) -> str:
    prompt_text = (prompt or "").strip()
    if not prompt_text:
        raise ValueError("Prompt cannot be empty.")

    augmented_prompt = augment_prompt(prompt_text)

    try:
        from llama_cpp import Llama

        model_path = resolve_model_path()
        if model_path is None:
            raise FileNotFoundError("No GGUF model was found in the model/ directory.")

        threads = max(1, min(8, os.cpu_count() or 1))
        llm = Llama(
            model_path=str(model_path),
            n_ctx=2048,
            n_threads=threads,
            verbose=False,
        )
        response = llm(
            augmented_prompt,
            max_tokens=220,
            temperature=0.2,
            stop=["<|im_end|>", "</s>"],
            echo=False,
        )
        text = response["choices"][0]["text"].strip()
        return text or _offline_fallback(prompt_text)
    except Exception:
        return _generate_via_http(augmented_prompt, prompt_text)


def _generate_via_http(augmented_prompt: str, prompt_text: str) -> str:
    payload = {
        "messages": [
            {"role": "system", "content": "You are YieldGuard, a helpful agricultural assistant."},
            {"role": "user", "content": augmented_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 220,
        "stream": False,
    }

    try:
        response = requests.post(LLAMA_CPP_URL, json=payload, timeout=120)
        response.raise_for_status()
    except requests.RequestException:
        return _offline_fallback(prompt_text)

    try:
        data = response.json()
    except ValueError:
        return _offline_fallback(prompt_text)

    choices = data.get("choices", [])
    if not choices:
        return _offline_fallback(prompt_text)

    message = choices[0].get("message", {})
    text = message.get("content", "")
    return text.strip() or _offline_fallback(prompt_text)


def _offline_fallback(prompt: str) -> str:
    prompt_lower = prompt.lower()

    if any(keyword in prompt_lower for keyword in ["disease", "pest", "fungus", "blight", "rot"]):
        return (
            "Inspect the affected plants closely and isolate any severely infected samples. "
            "Remove damaged tissue, improve airflow, and avoid wetting the foliage overnight."
        )

    if any(keyword in prompt_lower for keyword in ["soil", "fertilizer", "nutrient", "compost"]):
        return (
            "Test the soil before adding fertilizer, then apply balanced nutrients based on the results. "
            "Avoid over-application and keep moisture consistent."
        )

    if any(keyword in prompt_lower for keyword in ["water", "irrigation", "drought", "rain"]):
        return (
            "Water deeply but infrequently so roots grow downward and the soil stays aerated. "
            "Adjust based on rainfall and crop stage."
        )

    if any(keyword in prompt_lower for keyword in ["market", "price", "harvest", "storage"]):
        return (
            "Plan harvest timing around maturity and market demand, then dry and store produce under clean, dry conditions."
        )

    if any(keyword in prompt_lower for keyword in ["crop", "plant", "seed", "field"]):
        return (
            "Use healthy seed, prepare the field well, and monitor for pests or nutrient stress early."
        )

    return (
        "A practical first step is to observe the crops closely, note the symptoms, and compare them with local extension guidance before applying treatment."
    )
