import sys
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import StreamingResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

# FIXED: Replaced array index indexing with rock-solid explicit path parent resolution
SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rag import load_corpus, build_or_load_vector_index
from retrieval import generate_reply_stream 

STATIC_DIR = PROJECT_ROOT / "static"
TEMPLATES_DIR = PROJECT_ROOT / "templates"

# FIXED: Replaced deprecated on_event tracking hooks with modern, clean context manager lifespans
DOCUMENTS_COUNT = 0

@asynccontextmanager
async def lifespan(app: FastAPI):
    global DOCUMENTS_COUNT
    try:
        corpus = load_corpus()
        DOCUMENTS_COUNT = len(corpus)
        # Pre-build or load your flat numpy vector index matrix file right at startup
        build_or_load_vector_index()
        print(f"Speed Optimization: Built active RAM links with {DOCUMENTS_COUNT} corpus files.")
    except Exception as e:
        print(f"Startup Lifespan Warning: {e}")
    yield

class GenerateRequest(BaseModel):
    prompt: str

app = FastAPI(title="YieldGuard", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

@app.get("/", include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")

@app.get("/health", include_in_schema=False)
async def health():
    return {
        "status": "ok",
        "model": "llama.cpp",
        "corpus_documents": DOCUMENTS_COUNT,
        "corpus_dir": str((PROJECT_ROOT / "data").resolve()),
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
        iterator = sync_token_iterator()
        while True:
            try:
                chunk = await run_in_threadpool(next, iterator)
                yield chunk
            except StopIteration:
                break
            except Exception as exc:
                err_msg = str(exc)
                if "StopIteration" in err_msg or "coroutine raised StopIteration" in err_msg:
                    break
                yield f"\n[Streaming Error: {err_msg}]"
                break

    return StreamingResponse(async_token_generator(), media_type="text/plain")
