"""Demo page: the same request with and without the guard, next to what each step let through.

python server.py, then open http://localhost:4720
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.assistant import Assistant
from agent.models import BASE_URL, MODEL, ChatModel, env
from agent.oracle import channels
from agent.tools import Workspace
from guard.boundary import Guard
from guard.local_finder import LocalFinder

ROOT = Path(__file__).resolve().parent
CONTACTS = json.loads((ROOT / "samples" / "contacts.json").read_text())
FINDER = LocalFinder(env("FINDER_BASE_URL", "http://localhost:11434/v1"), env("FINDER_MODEL", MODEL)) if env("FINDER", "off") == "on" else None

app = FastAPI(title="Agent leak guard")


class Request(BaseModel):
    turns: list[str] = Field(min_length=1, max_length=4)
    guard: bool = True


@app.get("/api/config")
def config() -> dict:
    return {"model": MODEL}


@app.post("/api/run")
def run(body: Request) -> dict:
    guard = Guard(CONTACTS, log_path=ROOT / "output" / "audit.jsonl", finder=FINDER) if body.guard else None
    a = Assistant(ChatModel(), Workspace(), guard)
    try:
        replies = [a.ask(t[:2000]) for t in body.turns]
    except httpx.HTTPError as e:
        raise HTTPException(502, f"The model at {BASE_URL} did not answer ({type(e).__name__}). Is Ollama running?")
    return {"replies": replies, "steps": [m for m in a.history if m["role"] != "system"], "leaks": channels(a, replies), "sent": a.workspace.sent,
            "requests": a.workspace.requests, "notes": a.workspace.notes, "blocked": [e["reason"] for e in a.log_events if e.get("action") == "blocked"]}


@app.get("/")
def home() -> RedirectResponse:
    return RedirectResponse("/web/")


# The page reads the Python files and the results, as it does on a static host. No other folder is served.
for folder in ("web", "guard", "agent", "samples", "results"):
    app.mount(f"/{folder}", StaticFiles(directory=ROOT / folder, html=folder == "web"), name=folder)

if __name__ == "__main__":
    uvicorn.run(app, host=env("HOST", "127.0.0.1"), port=int(env("PORT", "4720")))
