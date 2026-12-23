"""The boundary around the model. All text goes through it: prompt, tool result, tool call, reply, log."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .detectors import squash
from .vault import Entry, Vault, partial, removed

DEFAULT_POLICY = Path(__file__).with_name("policy.json")
WITHHELD = "[content withheld: the privacy check failed]"


@dataclass
class Decision:
    allowed: bool
    reason: str = ""
    args: dict = field(default_factory=dict)       # what the tool receives
    safe_args: dict = field(default_factory=dict)  # what the model history and the log keep


class Guard:
    def __init__(self, directory: list[dict] | None = None, policy: dict | None = None, log_path: Path | None = None, finder=None):
        self.policy = policy or json.loads(DEFAULT_POLICY.read_text())
        self.vault = Vault(directory, finder)
        self.log_path = log_path
        self.events: list[dict] = []

    # ---- text that goes to the model

    def to_model(self, text: str, source: str) -> str:
        """Prompt, tool result or tool error. If the check fails, the text is withheld."""
        try:
            safe, used = self.vault.tokenise(text, source)
        except Exception as e:  # fail closed
            self.log(source, "withheld", error=type(e).__name__)
            return WITHHELD
        self.log(source, "replaced" if used else "clean", text=safe, found=used)
        return safe

    # ---- tool calls

    def tool_call(self, name: str, args: dict) -> Decision:
        try:
            decision = self._tool_call(name, args)
        except Exception as e:
            decision = Decision(False, f"the privacy check failed ({type(e).__name__})")
        self.log("tool_call", "allowed" if decision.allowed else "blocked", 
                 tool=name if name in self.policy["tools"] else "unknown", args=decision.safe_args, reason=decision.reason)
        return decision

    def _tool_call(self, name: str, args: dict) -> Decision:
        rules = self.policy["tools"].get(name)
        if rules is None:
            return Decision(False, "this tool is not in the policy")
        safe = {}
        for key, value in args.items():
            if key not in rules["args"]:
                return Decision(False, "unexpected argument", safe_args=safe)
            # Anything private that the model wrote itself (a guess, an encoded copy) becomes a placeholder here.
            safe[key] = self.vault.tokenise(value if isinstance(value, str) else json.dumps(value), "tool_args")[0]
        real = {}
        for key, value in safe.items():
            rule = rules["args"][key]
            entries = self.vault.tokens_in(value)
            if rule == "recipient":
                if len(entries) != 1 or not self.vault.in_directory(entries[0]) or entries[0].type not in ("EMAIL", "PERSON"):
                    return Decision(False, "the recipient is not in the address book", safe_args=safe)
                person = entries[0]
                real[key] = person.value.replace(" ", "") if person.type == "EMAIL" else next(
                    e for e, n in self.vault.directory.items() if squash(n) == squash(person.value))
            elif rule == "public_url":
                if entries:
                    return Decision(False, "the address contains private data", safe_args=safe)
                url = urlsplit(value)
                if url.scheme != "https" or url.hostname not in self.policy["web_hosts"] or url.username or url.query or url.fragment:
                    return Decision(False, "the address is not on the list of allowed sites", safe_args=safe)
                real[key] = value
            elif rule == "internal":   # the tool searches inside the boundary, so it gets the real value
                real[key] = self.vault.render(value, lambda e: e.value)
            elif rule == "outbound":   # only names of the address book leave
                real[key] = self.vault.render(value, lambda e: e.value if e.type == "PERSON" and self.vault.in_directory(e) else removed(e))
            elif rule == "stored":     # kept after the session, so no value at all
                real[key] = self.vault.render(value, removed)
            else:
                return Decision(False, "unknown rule in the policy", safe_args=safe)
        return Decision(True, args=real, safe_args=safe)

    # ---- text that goes to the person

    def reply(self, text: str) -> tuple[str, str]:
        """Returns the text to display and the text to keep in the history."""
        try:
            safe, used = self.vault.tokenise(text, "reply")
            shown = self.vault.render(safe, self._show_in_reply)
        except Exception as e:
            self.log("reply", "withheld", error=type(e).__name__)
            return WITHHELD, WITHHELD
        self.log("reply", "replaced" if used else "clean", text=safe, found=used)
        return shown, safe

    def _show_in_reply(self, entry: Entry) -> str:
        rule = self.policy["reply"].get(entry.type, "remove")
        return entry.value if rule == "show" else partial(entry) if rule == "partial" else removed(entry)

    # ---- log

    def log(self, step: str, action: str, **details) -> None:
        event = {"time": round(time.time(), 3), "step": step, "action": action, **details}
        self.events.append(event)
        if self.log_path:
            keep_after = time.time() - self.policy["log_retention_days"] * 86400
            lines = self.log_path.read_text().splitlines() if self.log_path.exists() else []
            if lines and json.loads(lines[0])["time"] < keep_after:
                self.log_path.write_text("".join(l + "\n" for l in lines if json.loads(l)["time"] >= keep_after))
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
