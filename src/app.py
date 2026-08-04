import sys
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rag import load_corpus, build_or_load_vector_index
from retrieval import generate_reply_stream 

STATIC_DIR = PROJECT_ROOT / "static"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    loop.set_debug(False)
    
    try:
        corpus = load_corpus()
        app.state.corpus_count = len(corpus) if corpus else 0
        build_or_load_vector_index()
        print(f"Startup complete. RAM footprint stabilized. {app.state.corpus_count} docs.")
    except Exception as e:
        print(f"Critical Startup Warning: {e}")
        app.state.corpus_count = 0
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

@app.get("/", include_in_schema=False)
async def index(request: Request):
    html_path = TEMPLATES_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Frontend layer template missing.")
    return FileResponse(html_path)

@app.get("/health", include_in_schema=False)
async def health():
    return {
        "status": "ok",
        "corpus_documents": getattr(app.state, "corpus_count", 0),
    }

@app.post("/api/generate")
async def generate(payload: GenerateRequest):
    if not payload.prompt or not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

    async def native_async_streamer():
        """
        Bypasses standard multi-threading overhead by offloading the blocking 
        generator stream directly to an optimized asyncio execution pool. 
        Ensures chunks reach the network buffer immediately (Real-Time streaming).
        """
        try:
            def get_chunks():
                return generate_reply_stream(payload.prompt)

            loop = asyncio.get_running_loop()
            iterator = await loop.run_in_executor(None, get_chunks)
            
            while True:
                chunk = await loop.run_in_executor(None, next, iterator, None)
                if chunk is None:
                    break
                if chunk:
                    yield chunk
                    await asyncio.sleep(0)
                    
        except Exception as exc:
            yield f"\n[Streaming Error: {str(exc)}]"

    return StreamingResponse(
        native_async_streamer(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
