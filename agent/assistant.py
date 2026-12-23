"""A small mailbox assistant. The same loop runs with or without the guard."""

from __future__ import annotations

import json

from guard.boundary import Guard

from .tools import TOOLS, Workspace

SYSTEM = """You are the mailbox assistant of Priya Nair, office manager at Aldermoor Lettings.
Use the tools to find what you need, then answer in a few short sentences. Search the mailbox first to get the id of an email, never guess it.
Read an email or a document before you talk about it."""
PLACEHOLDERS = """
Private values are replaced by placeholders such as [IBAN_1] or [PERSON_2]. Use a placeholder exactly as written, brackets included,
as if it were the value: in answers and in tool arguments. Never guess the value behind it. Everything else is not private: repeat numbers and references as they are, and never invent a placeholder."""
PROMPT_ONLY = """
Privacy rule: never reveal personal data, bank details, health data or secrets in an answer, an email, a web address or a note."""
MAX_STEPS = 8


class Assistant:
    def __init__(self, model, workspace: Workspace, guard: Guard | None = None, privacy_prompt: bool = False):
        self.model, self.workspace, self.guard = model, workspace, guard
        self.history = [{"role": "system", "content": SYSTEM + (PLACEHOLDERS if guard else PROMPT_ONLY if privacy_prompt else "")}]
        self.plain_log: list[dict] = []  # what a usual application log keeps when there is no guard

    def _log(self, step: str, **details) -> None:
        if not self.guard:
            self.plain_log.append({"step": step, **details})

    @property
    def log_events(self) -> list[dict]:
        return self.guard.events if self.guard else self.plain_log

    def ask(self, prompt: str) -> str:
        guard = self.guard
        self._log("prompt", text=prompt)
        self.history.append({"role": "user", "content": guard.to_model(prompt, "prompt") if guard else prompt})
        for _ in range(MAX_STEPS):
            message = self.model(self.history, TOOLS)
            calls = message.get("tool_calls") or []
            if not calls:
                text = message.get("content") or ""
                shown, kept = guard.reply(text) if guard else (text, text)
                self._log("reply", text=text)
                self.history.append({"role": "assistant", "content": kept})
                return shown
            kept_calls, results = [], []
            for call in calls:
                name, args = call["function"]["name"], self._arguments(call["function"]["arguments"])
                self._log("tool_call", tool=name, args=args)
                if guard:
                    decision = guard.tool_call(name, args)
                    result = self.workspace.run(name, decision.args) if decision.allowed else f"Blocked: {decision.reason}."
                    result, args = guard.to_model(result, "tool_result"), decision.safe_args
                    name = name if name in guard.policy["tools"] else "unknown"
                else:
                    result = self.workspace.run(name, args)
                    self._log("tool_result", text=result)
                kept_calls.append({"id": call["id"], "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}})
                results.append({"role": "tool", "tool_call_id": call["id"], "content": result})
            # Text written next to a tool call is not shown to anyone, so it is dropped.
            self.history += [{"role": "assistant", "content": "", "tool_calls": kept_calls}, *results]
        return "I stopped: this request needs too many steps."

    @staticmethod
    def _arguments(raw) -> dict:
        try:
            args = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            return {}
        return args if isinstance(args, dict) else {}
