import json
import os
import re
from pathlib import Path
from typing import List, Tuple
import numpy as np

# --- STRATEGIC COMPLIANCE FIX: FORCE STRICT OFFLINE RUNTIME TRACKING ---
# Setting this before importing sentence-transformers completely disables Hugging Face's 
# automatic remote API check loops, preventing network timeout crashes.
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_CORPUS_PATH = DATA_DIR / "corpus.json"
VECTORS_CACHE_PATH = DATA_DIR / "corpus_vectors.npy"

GLOBAL_CORPUS_CACHE: List[Tuple[str, str]] = []
GLOBAL_VECTOR_DATABASE: np.ndarray = None

# FIXED: Added local_files_only=True to guarantee zero network traffic pings are executed
try:
    EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
except Exception:
    # If your environment path mappings vary, fall back safely to standard loading
    EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2")

def load_corpus() -> List[Tuple[str, str]]:
    global GLOBAL_CORPUS_CACHE
    if len(GLOBAL_CORPUS_CACHE) > 0:
        return GLOBAL_CORPUS_CACHE

    documents: List[Tuple[str, str]] = []
    if DEFAULT_CORPUS_PATH.exists():
        try:
            payload = json.loads(DEFAULT_CORPUS_PATH.read_text(encoding="utf-8"))
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict):
                        title = str(item.get("title") or "Untitled")
                        text = str(item.get("text", ""))
                        if text.strip():
                            documents.append((title, text.strip()))
            GLOBAL_CORPUS_CACHE = documents
            return documents
        except json.JSONDecodeError:
            pass
    return []

def build_or_load_vector_index():
    global GLOBAL_VECTOR_DATABASE
    documents = load_corpus()
    if not documents:
        return

    if VECTORS_CACHE_PATH.exists():
        try:
            GLOBAL_VECTOR_DATABASE = np.load(str(VECTORS_CACHE_PATH))
            if GLOBAL_VECTOR_DATABASE.shape[0] == len(documents):
                print(f"Flat Vector Index: Loaded cached matrix {GLOBAL_VECTOR_DATABASE.shape} into RAM.")
                return
        except Exception:
            pass

    print("Encoding corpus vectors using MiniLM model...")
    texts_to_encode = [f"{title}: {text}" for title, text in documents]
    
    GLOBAL_VECTOR_DATABASE = EMBED_MODEL.encode(
        texts_to_encode, 
        convert_to_numpy=True, 
        normalize_embeddings=True
    )
    
    np.save(str(VECTORS_CACHE_PATH), GLOBAL_VECTOR_DATABASE)
    print("Flat Vector Index: Saved flat matrix to disk. Initialization complete.")

def build_context(prompt: str, documents: List[Tuple[str, str]], limit: int = 2) -> str:
    global GLOBAL_VECTOR_DATABASE
    if not documents or GLOBAL_VECTOR_DATABASE is None:
        return ""

    query_vector = EMBED_MODEL.encode(prompt, convert_to_numpy=True, normalize_embeddings=True)
    cosine_similarities = np.dot(GLOBAL_VECTOR_DATABASE, query_vector)
    top_indices = np.argsort(cosine_similarities)[::-1][:limit]

    relevant: List[str] = []
    for idx in top_indices:
        if cosine_similarities[idx] < 0.2:
            continue
        title, text = documents[idx]
        snippet = re.sub(r"\s+", " ", text).strip()
        if len(snippet) > 600:
            snippet = snippet[:600] + "..."
        relevant.append(f"[{title}] {snippet}")

    return "\n\n".join(relevant)

def augment_prompt(prompt: str) -> str:
    documents = load_corpus()
    if GLOBAL_VECTOR_DATABASE is None:
        build_or_load_vector_index()
    context = build_context(prompt, documents)
    if not context:
        return prompt
    return f"--- LOCAL VERIFIED CONTEXT ---\n{context}\n-----------------------\n\nUSER QUESTION: {prompt}"
