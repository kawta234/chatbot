from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

import json
import sys
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api.retriever import retrieve, build_context
from api.chat      import stream_answer

app = FastAPI(title="Hightech RAG API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str
    history:  list[dict] = []   # [{role: "user"|"assistant", content: "..."}]


@app.get("/health")
def health():
    return {"status": "ok", "model": "gpt-4.1-mini"}


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    question = req.question.strip()
    if not question:
        async def empty():
            yield 'data: {"error": "Question vide"}\n\n'
        return StreamingResponse(empty(), media_type="text/event-stream")

    # Retrieval enrichi avec l'historique
    chunks  = retrieve(question, history=req.history)
    context = build_context(chunks)

    async def event_generator() -> AsyncIterator[str]:
        import asyncio
        import concurrent.futures
        loop     = asyncio.get_event_loop()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        def generate():
            return list(stream_answer(question, context, history=req.history))

        tokens = await loop.run_in_executor(executor, generate)

        for token in tokens:
            payload = json.dumps({"token": token}, ensure_ascii=False)
            yield f"data: {payload}\n\n"

        sources = [
            {"titre": c["titre"], "source": c["source"], "score": c["score"]}
            for c in chunks
        ]
        done_payload = json.dumps({"done": True, "sources": sources}, ensure_ascii=False)
        yield f"data: {done_payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )