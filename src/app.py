import asyncio
from pathlib import Path
import sys

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import StreamingResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]  # Ensure exact path alignment back to project root
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rag import load_corpus
from retrieval import generate_reply, generate_reply_stream 

STATIC_DIR = ROOT / "static"
TEMPLATES_DIR = ROOT / "templates"

class GenerateRequest(BaseModel):
    prompt: str

app = FastAPI(title="YieldGuard", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

DOCUMENTS_COUNT = 0

@app.on_event("startup")
async def startup_event():
    global DOCUMENTS_COUNT
    try:
        corpus = load_corpus()
        DOCUMENTS_COUNT = len(corpus)
        print(f"Speed Optimization: Active context link built with {DOCUMENTS_COUNT} corpus documents in RAM.")
    except Exception as e:
        print(f"Warning during startup corpus load: {e}")

@app.get("/", include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")

@app.get("/health", include_in_schema=False)
async def health():
    return {
        "status": "ok",
        "model": "llama.cpp",
        "corpus_documents": DOCUMENTS_COUNT,
        "corpus_dir": str((ROOT / "data").resolve()),
    }


@app.post("/api/generate")
async def generate(payload: GenerateRequest):
    if not payload.prompt or not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

    def sync_token_iterator():
        try:
            for chunk in generate_reply_stream(payload.prompt):
                yield chunk
        except Exception as exc:
            yield f"\n[Backend Error: {str(exc)}]"

    async def async_token_generator():
        # Instantiate your iterator directly inside the generator execution environment
        iterator = sync_token_iterator()
        
        while True:
            try:
                # Safely pull the next string chunk using non-blocking thread-executor execution pools
                chunk = await run_in_threadpool(next, iterator)
                yield chunk
            except StopIteration:
                # FIXED: Break out of the infinite generator cycle silently and cleanly
                break
            except RuntimeWarning as rw:
                if "coroutine raised StopIteration" in str(rw):
                    break
                yield f"\n[Streaming Error: {str(rw)}]"
                break
            except Exception as exc:
                # FIXED: Double-check if the underlying message text contains a StopIteration flag
                err_msg = str(exc)
                if "StopIteration" in err_msg or "coroutine raised StopIteration" in err_msg:
                    break
                yield f"\n[Streaming Error: {err_msg}]"
                break

    return StreamingResponse(async_token_generator(), media_type="text/plain")
