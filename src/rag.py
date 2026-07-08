import json
import os
import re
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DEFAULT_CORPUS_PATH = DATA_DIR / "corpus.json"


def iter_corpus_files(data_dir: Path | None = None) -> List[Path]:
    base_dir = data_dir or DATA_DIR
    if not base_dir.exists():
        return []

    files = []
    for pattern in ("*.json", "*.txt", "*.md"):
        files.extend(sorted(base_dir.glob(pattern)))
    return files


def load_corpus(data_dir: Path | None = None) -> List[Tuple[str, str]]:
    documents: List[Tuple[str, str]] = []

    corpus_path = DEFAULT_CORPUS_PATH
    if corpus_path.exists():
        try:
            payload = json.loads(corpus_path.read_text(encoding="utf-8"))
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict):
                        title = str(item.get("title", "Untitled"))
                        text = str(item.get("text", ""))
                        if text.strip():
                            documents.append((title, text.strip()))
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

    return documents


def build_context(prompt: str, documents: List[Tuple[str, str]], limit: int = 4) -> str:
    if not documents:
        return ""

    relevant: List[str] = []
    for title, text in documents[:limit]:
        snippet = re.sub(r"\s+", " ", text).strip()
        if len(snippet) > 800:
            snippet = snippet[:800] + "..."
        relevant.append(f"[{title}] {snippet}")

    return "\n\n".join(relevant)


def augment_prompt(prompt: str) -> str:
    documents = load_corpus()
    context = build_context(prompt, documents)
    if not context:
        return prompt

    return (
        "Use the following context when answering. If the answer is not present, say so clearly.\n\n"
        f"Context:\n{context}\n\nQuestion: {prompt}"
    )
