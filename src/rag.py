import json
import os
from pathlib import Path
from typing import List, Tuple
import numpy as np

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false" 

import torch

torch.set_num_threads(2)

from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_CORPUS_PATH = DATA_DIR / "corpus.json"
VECTORS_CACHE_PATH = DATA_DIR / "corpus_vectors.npy"

GLOBAL_CORPUS_CACHE: List[Tuple[str, str]] = []
GLOBAL_VECTOR_DATABASE: np.ndarray = None

EMBED_MODEL = None
try:
    EMBED_MODEL = SentenceTransformer(
        "all-MiniLM-L6-v2",
        local_files_only=True,
        device="cpu",
    )
except Exception as exc:
    print(f"Retrieval disabled: local embedding model unavailable ({exc}).")

def load_corpus() -> List[Tuple[str, str]]:
    global GLOBAL_CORPUS_CACHE
    if GLOBAL_CORPUS_CACHE:
        return GLOBAL_CORPUS_CACHE

    documents: List[Tuple[str, str]] = []
    if DEFAULT_CORPUS_PATH.exists():
        try:
            payload = json.loads(DEFAULT_CORPUS_PATH.read_text(encoding="utf-8"))
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict):
                        title = str(item.get("title") or item.get("source_file") or "Untitled")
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
    if not documents or EMBED_MODEL is None:
        return

    if VECTORS_CACHE_PATH.exists():
        try:
            GLOBAL_VECTOR_DATABASE = np.load(str(VECTORS_CACHE_PATH), mmap_mode="r", allow_pickle=False)
            if GLOBAL_VECTOR_DATABASE.shape[0] == len(documents):
                print(f"Flat Vector Index: Memory-Mapped matrix {GLOBAL_VECTOR_DATABASE.shape} successfully.")
                return
        except Exception:
            pass

    print("Encoding corpus vectors using MiniLM model...")
    texts_to_encode = [f"{title}: {text}" for title, text in documents]
    
    encoded_vectors = EMBED_MODEL.encode(
        texts_to_encode, 
        convert_to_numpy=True, 
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32
    )
    
    np.save(str(VECTORS_CACHE_PATH), encoded_vectors)
    # Re-open the saved database as an active memory-map file to free standard heap memory space
    GLOBAL_VECTOR_DATABASE = np.load(str(VECTORS_CACHE_PATH), mmap_mode="r", allow_pickle=False)
    print("Flat Vector Index: Saved and memory-mapped flat matrix to disk.")

def build_context(prompt: str, documents: List[Tuple[str, str]], limit: int = 1) -> str:
    global GLOBAL_VECTOR_DATABASE
    if not documents or GLOBAL_VECTOR_DATABASE is None or EMBED_MODEL is None:
        return ""

    # Generate the query array
    query_vector = EMBED_MODEL.encode(
        prompt, 
        convert_to_numpy=True, 
        normalize_embeddings=True,
        show_progress_bar=False
    )
    
    # Fast dot product across matrix space
    cosine_similarities = np.dot(GLOBAL_VECTOR_DATABASE, query_vector)
   
    if len(cosine_similarities) > limit:
        top_indices = np.argpartition(cosine_similarities, -limit)[-limit:]
        top_indices = top_indices[np.argsort(cosine_similarities[top_indices])[::-1]]
    else:
        top_indices = np.argsort(cosine_similarities)[::-1]

    relevant: List[str] = []
    for idx in top_indices:
        score = cosine_similarities[idx]
        if score < 0.2:
            continue
        title, text = documents[idx]
        
        # OPTIMIZATION: Use slice notation directly on string data instead of split/join.
        # This prevents thousands of micro-allocations inside Python's runtime loop.
        snippet = text[:300].replace('\n', ' ')
        if len(text) > 300:
            snippet += "..."
            
        relevant.append(f"[{title}] {snippet}")

    return "\n\n".join(relevant)

def augment_prompt(prompt: str) -> str:
    if EMBED_MODEL is None:
        return ""

    documents = load_corpus()
    if GLOBAL_VECTOR_DATABASE is None:
        build_or_load_vector_index()
    context = build_context(prompt, documents)
    if not context:
        return ""
    return f"--- LOCAL VERIFIED CONTEXT ---\n{context}\n-----------------------"
