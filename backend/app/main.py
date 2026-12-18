import json
import os
import sqlite3
from pathlib import Path
from typing import Iterator

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:1.7b")
DB_PATH = Path(os.getenv("DATABASE_PATH", "/app/data/mavrick.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="MAVRICK API", version="0.1.0")


def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


class ChatRequest(BaseModel):
    message: str


@app.get("/api/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            models = [m.get("name") for m in response.json().get("models", [])]
        return {
            "status": "online",
            "ollama": "connected",
            "model": OLLAMA_MODEL,
            "model_available": OLLAMA_MODEL in models,
        }
    except Exception as exc:
        return {"status": "degraded", "ollama": "unavailable", "detail": str(exc)}


@app.get("/api/history")
async def history():
    conn = connect_db()
    rows = conn.execute(
        "SELECT role, content, created_at FROM messages ORDER BY id ASC"
    ).fetchall()
    conn.close()
    return [{"role": r[0], "content": r[1], "created_at": r[2]} for r in rows]


@app.delete("/api/history")
async def clear_history():
    conn = connect_db()
    conn.execute("DELETE FROM messages")
    conn.commit()
    conn.close()
    return {"ok": True}


@app.post("/api/chat")
async def chat(body: ChatRequest):
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    conn = connect_db()
    prior = conn.execute(
        "SELECT role, content FROM messages ORDER BY id DESC LIMIT 12"
    ).fetchall()
    conn.close()
    prior.reverse()

    messages = [{
        "role": "system",
        "content": (
            "You are MAVRICK, a helpful personal AI assistant. "
            "You currently have chat and local conversation history only. "
            "Do not claim to control the computer, browse the web, create accounts, "
            "or use external services unless those tools are actually connected. "
            "Be honest about your current capabilities. Respond in the user's language."
        )
    }]
    messages.extend({"role": role, "content": content} for role, content in prior)
    messages.append({"role": "user", "content": message})

    async def stream() -> Iterator[str]:
        full_answer = ""
        try:
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "POST",
                    f"{OLLAMA_BASE_URL}/api/chat",
                    json={
                        "model": OLLAMA_MODEL,
                        "messages": messages,
                        "stream": True,
                        "think": False,
                        "options": {"num_ctx": 4096, "temperature": 0.7},
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        item = json.loads(line)
                        token = item.get("message", {}).get("content", "")
                        if token:
                            full_answer += token
                            yield f"data: {json.dumps({'token': token}, ensure_ascii=False)}\n\n"
                        if item.get("done"):
                            break

            conn = connect_db()
            conn.execute("INSERT INTO messages(role, content) VALUES('user', ?)", (message,))
            conn.execute("INSERT INTO messages(role, content) VALUES('assistant', ?)", (full_answer,))
            conn.commit()
            conn.close()
            yield "data: [DONE]\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
