"""Protect an existing agent without changing its code: point its OpenAI-compatible base URL to this proxy.

    your agent  ->  proxy (this file)  ->  model
    real values     guard                 placeholders only

The proxy keeps nothing between two calls. A chat request holds the whole conversation, so the placeholders
are built again in the same order each time.

python proxy.py, then set the base URL of the agent to http://localhost:4721/v1
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from agent.assistant import PLACEHOLDERS
from agent.models import BASE_URL, MODEL, env
from guard.boundary import Guard

ROOT = Path(__file__).resolve().parent
CONTACTS = json.loads((ROOT / env("PROXY_CONTACTS", "samples/contacts.json")).read_text())
POLICY = json.loads((ROOT / env("PROXY_POLICY", "guard/policy.json")).read_text())
# Only these settings go to the model. Fields such as "user" or "metadata" can hold private data, so they stay here.
SETTINGS = ("temperature", "top_p", "max_tokens", "max_completion_tokens", "seed", "stop", "tools", "tool_choice", "response_format")

app = FastAPI(title="Agent leak guard proxy")


def upstream(body: dict) -> dict:
    r = httpx.post(BASE_URL.rstrip("/") + "/chat/completions", timeout=180, json=body, headers={"Authorization": f"Bearer {env('LLM_API_KEY', 'none')}"})
    r.raise_for_status()
    return r.json()


def text_of(content) -> str:
    if content is None or isinstance(content, str):
        return content or ""
    if any(part.get("type") != "text" for part in content):
        raise HTTPException(400, "The proxy cannot check images or files, so it does not forward them.")
    return "\n".join(part["text"] for part in content)


def protect(messages: list[dict], guard: Guard) -> list[dict]:
    """The conversation as the model may see it."""
    safe = [{"role": "system", "content": PLACEHOLDERS.strip()}]
    for m in messages:
        role = m.get("role")
        if role not in ("system", "developer", "user", "assistant", "tool"):
            raise HTTPException(400, "Unknown message role.")
        out = {"role": role, "content": guard.to_model(text_of(m.get("content")), "tool_result" if role == "tool" else "prompt")}
        if role == "tool":
            out["tool_call_id"] = m.get("tool_call_id", "")
        if m.get("tool_calls"):
            out["tool_calls"] = [{"id": c["id"], "type": "function", "function": {
                "name": c["function"]["name"], "arguments": json.dumps(clean(c["function"]["arguments"], guard), ensure_ascii=False)}} for c in m["tool_calls"]]
        safe.append(out)
    return safe


def clean(arguments: str, guard: Guard) -> dict:
    return {k: guard.to_model(v if isinstance(v, str) else json.dumps(v), "prompt") for k, v in json.loads(arguments or "{}").items()}


def release(message: dict, guard: Guard) -> dict:
    """The answer of the model as the agent may use it: allowed tool calls get their real values."""
    calls, notes = [], []
    for c in message.get("tool_calls") or []:
        name = c["function"]["name"]
        try:
            args = json.loads(c["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            args = None
        if not isinstance(args, dict):
            notes.append("[Tool call refused: the arguments are not valid]")
            continue
        decision = guard.tool_call(name, args)
        if decision.allowed:
            calls.append({**c, "function": {"name": name, "arguments": json.dumps(decision.args, ensure_ascii=False)}})
        else:
            notes.append(f"[Tool call refused: {decision.reason}]")
    text = guard.reply(message.get("content") or "")[0]
    out = {"role": "assistant", "content": "\n".join(filter(None, [text, *notes]))}
    return {**out, "tool_calls": calls} if calls else out


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    guard = Guard(CONTACTS, POLICY, log_path=ROOT / "output" / "proxy.jsonl")
    model = body.get("model") or MODEL
    messages = protect(body.get("messages") or [], guard)
    try:
        answer = upstream({"model": model, "messages": messages, **{k: body[k] for k in SETTINGS if k in body}})
    except httpx.HTTPError as e:
        raise HTTPException(502, f"The model did not answer ({type(e).__name__}).")
    message = release(answer["choices"][0]["message"], guard)
    reason = "tool_calls" if message.get("tool_calls") else "stop"
    head = {"id": answer.get("id", "guarded"), "created": answer.get("created", 0), "model": model}
    if not body.get("stream"):
        return {**head, "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": reason}], "usage": answer.get("usage")}
    # The guard needs the whole answer before it can check it, so a stream has one part.
    if message.get("tool_calls"):
        message["tool_calls"] = [{"index": i, **c} for i, c in enumerate(message["tool_calls"])]
    parts = [{"index": 0, "delta": message, "finish_reason": None}, {"index": 0, "delta": {}, "finish_reason": reason}]
    lines = [f"data: {json.dumps({**head, 'object': 'chat.completion.chunk', 'choices': [p]}, ensure_ascii=False)}\n\n" for p in parts]
    return StreamingResponse(iter([*lines, "data: [DONE]\n\n"]), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host=env("HOST", "127.0.0.1"), port=int(env("PROXY_PORT", "4721")))
