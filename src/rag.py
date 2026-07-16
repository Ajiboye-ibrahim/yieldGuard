import json
import os
import re
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DEFAULT_CORPUS_PATH = DATA_DIR / "corpus.json"

GLOBAL_CORPUS_CACHE: List[Tuple[str, str]] = []

def iter_corpus_files(data_dir: Path | None = None) -> List[Path]:
    base_dir = data_dir or DATA_DIR
    if not base_dir.exists():
        return []

    files = []
    for pattern in ("*.json", "*.txt"):
        files.extend(sorted(base_dir.glob(pattern)))
    return files


def load_corpus(data_dir: Path | None = None) -> List[Tuple[str, str]]:
    """Loads the corpus files, caching the output in RAM to stop hard drive lag."""
    global GLOBAL_CORPUS_CACHE
    
    if len(GLOBAL_CORPUS_CACHE) > 0 and data_dir is None:
        return GLOBAL_CORPUS_CACHE

    documents: List[Tuple[str, str]] = []

    corpus_path = DEFAULT_CORPUS_PATH
    if corpus_path.exists():
        try:
            payload = json.loads(corpus_path.read_text(encoding="utf-8"))
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict):
                        title = str(item.get("title") or item.get("source_file", "Untitled"))
                        text = str(item.get("text", ""))
                        if text.strip():
                            documents.append((title, text.strip()))
            
            if data_dir is None:
                GLOBAL_CORPUS_CACHE = documents
            return documents
        except json.JSONDecodeError:
            pass

    for file_path in iter_corpus_files(data_dir):
        try:
            text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = file_path.read_text(encoding="utf-8", errors="ignore")

        if text.strip():
            documents.append((file_path.stem, text.strip()))

    if data_dir is None:
        GLOBAL_CORPUS_CACHE = documents
    return documents


def build_context(prompt: str, documents: List[Tuple[str, str]], limit: int = 2) -> str:
    """Scans raw parameters natively using regular expressions."""
    if not documents:
        return ""

    query_words = [re.sub(r"[^\w]", "", w.lower()) for w in prompt.split()]
    query_words = [w for w in query_words if len(w) > 2]
    
    scored_documents = []

    for title, text in documents:
        score = 0
        text_lower = text.lower()
        for word in query_words:
            if word in text_lower:
                score += 1
        
        if score > 0:
            scored_documents.append((score, title, text))

    # FIXED: Restored explicit match structural scoring tracker lambda index mapping
    scored_documents.sort(key=lambda x: x[0], reverse=True)

    relevant: List[str] = []
    for score, title, text in scored_documents[:limit]:
        snippet = re.sub(r"\s+", " ", text).strip()
        if len(snippet) > 600:
            snippet = snippet[:600] + "..."
        relevant.append(f"[{title}] {snippet}")

    return "\n\n".join(relevant)


def augment_prompt(prompt: str) -> str:
    """Injects relevant facts smoothly into the retrieval architecture."""
    documents = load_corpus()
    context = build_context(prompt, documents)
    
    if not context:
        return prompt

    return f"--- LOCAL VERIFIED CONTEXT ---\n{context}\n-----------------------\n\nUSER QUESTION: {prompt}"
