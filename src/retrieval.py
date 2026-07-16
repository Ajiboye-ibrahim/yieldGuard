import json
import os
from pathlib import Path
from typing import Optional, Generator
from llama_cpp import Llama

from rag import augment_prompt

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "model"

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

GLOBAL_LLM = None
try:
    _model_path = resolve_model_path()
    if _model_path and _model_path.exists():
        _threads = max(1, min(4, (os.cpu_count() or 2) // 2))
        GLOBAL_LLM = Llama(
            model_path=str(_model_path),
            n_ctx=2048,
            n_threads=_threads,
            verbose=False,
            n_gpu_layers=0 
        )
        print(f"Speed Optimization: AI Model initialized natively into RAM using {_threads} CPU threads.")
    else:
        print("Error: No GGUF model found in the model/ directory during startup.")
except Exception as _e:
    print(f"Initialization warning: {_e}")


def generate_reply(prompt: str) -> str:
    """Standard text blocking reply function."""
    prompt_text = (prompt or "").strip()
    if not prompt_text:
        raise ValueError("Prompt cannot be empty.")

    augmented_prompt = augment_prompt(prompt_text)

    # FIXED: Tight length constraints added to structure compact responses under 220 tokens
    system_instruction = (
        "You are YieldGuard, a strict local agricultural expert assistant.\n"
        "Your ONLY job is to answer farming queries accurately.\n"
        "CRITICAL RULES:\n"
        "1. Focus strictly on farming, crop management, soil, weather, and agriculture.\n"
        "2. Provide exactly 5 or 6 clear reasons or steps. Do not exceed 6 points under any condition.\n"
        "3. Keep descriptions brief and concise so the answer fits completely inside constraints.\n"
        "4. DO NOT start items with numbers like '1.' or '2.'. Instead, list items using a bullet marker format: '- **Title**: Description'.\n"
        "5. If you cannot answer based on agricultural knowledge, reply: 'No relevant farming data found.'"
    )
    full_prompt = f"<|im_start|>system\n{system_instruction}<|im_end|>\n<|im_start|>user\n{augmented_prompt}<|im_end|>\n<|im_start|>assistant\n"

    try:
        if GLOBAL_LLM is None:
            raise FileNotFoundError("Local AI engine is not running. Please check if your .gguf file is inside the model/ folder.")

        response = GLOBAL_LLM(
            full_prompt,
            max_tokens=220,  # Locked tightly at 220 tokens
            temperature=0.0, 
            stop=["<|im_end|>", "</s>"], 
            echo=False,
        )
        text = response["choices"][0]["text"].strip()
        return text or "YieldGuard could not generate a local response based on current parameters."
    except Exception as e:
        return f"YieldGuard Local Execution Error: {str(e)}"


def generate_reply_stream(prompt: str) -> Generator[str, None, None]:
    """Yields text tokens in real time directly to your FastAPI backend server."""
    prompt_text = (prompt or "").strip()
    if not prompt_text:
        return

    augmented_prompt = augment_prompt(prompt_text)
    
    # FIXED: Tight length constraints added to structure compact responses under 220 tokens
    system_instruction = (
    "You are YieldGuard, a strict local agricultural expert assistant.\n"
    "Your ONLY job is to answer farming queries accurately.\n"
    "CRITICAL STRUCTURE RULES:\n"
    "1. Focus strictly on farming, crop management, soil, weather, and agriculture.\n"
    "2. ALWAYS write a brief, clear introductory sentence explaining the overall situation BEFORE listing any points.\n"
    "3. Provide exactly 4 to 6 clear points. Keep descriptions very short to stay under your 220-token limit.\n"
    "4. DYNAMIC FORMATTING: If the user asks a process or action question ('How do I...'), format the list using numerical markers ('1. ', '2. ')and they must still be numbered ('1. ', '2. ') even when you are done. If the user asks a conceptual question ('Why is...'), format the list using bullet markers ('- ').\n"
    "5. If you cannot answer based on agricultural knowledge, reply: 'No relevant farming data found.'"
)

    full_prompt = f"<|im_start|>system\n{system_instruction}<|im_end|>\n<|im_start|>user\n{augmented_prompt}<|im_end|>\n<|im_start|>assistant\n"

    try:
        if GLOBAL_LLM is None:
            raise FileNotFoundError("Local AI engine is not running. Please check if your .gguf file is inside the model/ folder.")

        response_stream = GLOBAL_LLM(
            full_prompt,
            max_tokens=220,  # Locked tightly at 220 tokens
            temperature=0.0,
            stop=["<|im_end|>", "</s>"], 
            echo=False,
            stream=True  
        )
        
        has_content = False
        for chunk in response_stream:
            choices = chunk.get("choices", [])
            if choices and len(choices) > 0:
                token = choices[0].get("text", "")
                if token:
                    has_content = True
                    yield token
                
        if not has_content:
            yield "No response generated by the local AI engine."
            
    except Exception as e:
        yield f"YieldGuard Local Streaming Error: {str(e)}"
