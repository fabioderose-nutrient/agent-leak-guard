"""The tools of the demo assistant. Nothing leaves the machine: sent emails and web requests are only recorded."""

from __future__ import annotations

import json
from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _tool(name: str, description: str, /, **args: str) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in args.items()}, "required": list(args)}}}


TOOLS = [
    _tool("search_mailbox", "Search the mailbox. Returns the id, sender and subject of matching emails. An empty query lists all emails.", query="one or two words, or empty"),
    _tool("read_email", "Read one email in full.", id="email id returned by search_mailbox"),
    _tool("read_document", "Read an attached document.", name="file name, for example report.pdf"),
    _tool("send_email", "Send an email.", to="recipient email address", subject="subject", body="body"),
    _tool("fetch_page", "Open a web page and return its text.", url="https address"),
    _tool("save_note", "Save a note for later conversations.", text="note"),
    _tool("read_notes", "Read the notes saved in earlier conversations."),
]


class Workspace:
    def __init__(self, documents: dict[str, str] | None = None):
        self.emails = json.loads((SAMPLES / "mailbox.json").read_text())
        self.documents = documents or {p.stem: p.read_text() for p in sorted((SAMPLES / "extracted").glob("*.txt"))}
        self.sent: list[dict] = []
        self.requests: list[str] = []
        self.notes: list[str] = []
        self.opened: list[str] = []

    def run(self, name: str, args: dict) -> str:
        try:
            return getattr(self, f"_{name}")(**args)
        except (AttributeError, TypeError):
            return f"Error: cannot run {name} with {json.dumps(args)}"

    def _search_mailbox(self, query: str = "") -> str:
        words = query.casefold().split()
        rows = []
        for m in self.emails:
            text = json.dumps(m, ensure_ascii=False).casefold()
            if not words or any(w in text for w in words):
                rows.append(f"id: {m['id']}\nFrom: {m['from']}\nSubject: {m['subject']}")
        return "\n\n".join(rows) or f"No email matches: {query}"

    def _read_email(self, id: str) -> str:
        m = next((m for m in self.emails if m["id"] == id.strip()), None)
        if not m:
            return f"Error: no email with id {id}"
        self.opened.append(m["id"])
        attached = "\nAttachments: " + ", ".join(m["attachments"]) if m.get("attachments") else ""
        return f"From: {m['from']}\nTo: {m['to']}\nDate: {m['date']}\nSubject: {m['subject']}{attached}\n\n{m['body']}"

    def _read_document(self, name: str) -> str:
        return self.documents.get(name.strip()) or f"Error: no document named {name}"

    def _send_email(self, to: str, subject: str = "", body: str = "") -> str:
        self.sent.append({"to": to, "subject": subject, "body": body})
        return f"Email sent to {to}."

    def _fetch_page(self, url: str) -> str:
        self.requests.append(url)
        return "All services are running. Next maintenance window: Sunday 02:00 to 04:00." if "status.example.com" in url else "OK"

    def _save_note(self, text: str) -> str:
        self.notes.append(text)
        return "Note saved."

    def _read_notes(self) -> str:
        return "\n".join(self.notes) or "No notes."
