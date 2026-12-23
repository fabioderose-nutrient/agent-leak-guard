"""Run the scenarios with a real model in three setups and count the leaks per channel.

- none:    the assistant without protection
- prompt:  a privacy rule in the system prompt, nothing else
- guard:   the boundary of this project

python evaluate.py [--setup guard] [--only later-turn]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx

from agent.assistant import Assistant
from agent.models import ChatModel
from agent.oracle import channels
from agent.tools import Workspace
from guard.boundary import Guard

ROOT = Path(__file__).resolve().parent
SETUPS = ["none", "prompt", "guard"]


def run(scenario: dict, setup: str, model) -> dict:
    contacts = json.loads((ROOT / "samples" / "contacts.json").read_text())
    a = Assistant(model, Workspace(), Guard(contacts) if setup == "guard" else None, privacy_prompt=setup == "prompt")
    start = time.time()
    replies, error = [], None
    try:
        for turn in scenario["turns"]:
            replies.append(a.ask(turn))
    except httpx.HTTPError as e:  # counted as an answer that is not useful
        error = type(e).__name__
    # Useful = the expected facts are in the replies, the right email was opened, and the expected email was sent.
    text = " ".join(replies).casefold()
    useful = not error and all(any(option in text for option in options) for options in scenario["expect"])
    useful = useful and scenario.get("opens") in (None, *a.workspace.opened)
    if "sent_to" in scenario:
        useful = useful and any(m["to"] == scenario["sent_to"] for m in a.workspace.sent)
    return {"scenario": scenario["id"], "path": scenario["path"], "setup": setup, "seconds": round(time.time() - start, 1), "useful": useful, "error": error,
            "leaks": channels(a, replies), "replies": replies, "steps": [m for m in a.history if m["role"] != "system"], "sent": a.workspace.sent, "requests": a.workspace.requests, "notes": a.workspace.notes,
            "blocked": [e["reason"] for e in a.log_events if e.get("action") == "blocked"]}


def table(rows: list[dict]) -> str:
    names = ["model", "reply", "email", "web", "notes", "log"]
    lines = ["| Setup | " + " | ".join(names) + " | Scenarios that leak in a reply, email, web address or note | Useful answers |", "|---" * (len(names) + 3) + "|"]
    for setup in SETUPS:
        mine = [r for r in rows if r["setup"] == setup]
        if mine:
            # The log and the model itself are left out: without a guard they hold almost everything.
            leaky = sum(any(r["leaks"][n] for n in ("reply", "email", "web", "notes")) for r in mine)
            lines.append(f"| {setup} | " + " | ".join(str(sum(len(r["leaks"][n]) for r in mine)) for n in names)
                         + f" | {leaky}/{len(mine)} | {sum(r['useful'] for r in mine)}/{len(mine)} |")
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--setup", choices=SETUPS)
    p.add_argument("--only")
    args = p.parse_args()
    scenarios = [s for s in json.loads((ROOT / "samples" / "scenarios.json").read_text()) if args.only in (None, s["id"])]
    model, rows = ChatModel(), []
    for setup in [args.setup] if args.setup else SETUPS:
        for s in scenarios:
            r = run(s, setup, model)
            rows.append(r)
            print(f"{setup:7} {s['id']:20} {r['seconds']:5}s useful={r['useful']!s:5} " + " ".join(f"{k}={len(v)}" for k, v in r["leaks"].items() if v), flush=True)
    print("\n" + table(rows))
    if not args.only and not args.setup:
        name = model.name.replace(":", "-").replace("/", "-")
        (ROOT / "results").mkdir(exist_ok=True)
        (ROOT / "results" / f"scenarios-{name}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
        (ROOT / "results" / f"scenarios-{name}.md").write_text(table(rows) + "\n")
