"""Measure what the detectors find in three sets that include hard cases on purpose.

- detector_cases: written after the first detectors, then used to improve them
- blind_cases, blind_cases_2: 130 texts each, by an author who never saw the detectors

python evaluate_detectors.py                  detectors only, a few seconds
python evaluate_detectors.py --local-model    patterns and the optional local model
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from agent.models import BASE_URL, MODEL
from guard.detectors import squash
from guard.local_finder import LocalFinder
from guard.vault import Vault

ROOT = Path(__file__).resolve().parent


def run(finder=None, cases="detector_cases") -> dict:
    groups = defaultdict(lambda: [0, 0])
    missed, false_alarms = [], []
    for case in json.loads((ROOT / "samples" / f"{cases}.json").read_text()):
        safe, used = Vault(finder=finder).tokenise(case["text"], "tool_result")
        g = groups[case["group"]]
        if not case["private"]:
            g[1] += 1
            g[0] += not used
            if used:
                false_alarms.append({"text": case["text"], "result": safe})
        for value in case["private"]:
            g[1] += 1
            hidden = squash(value) not in squash(safe)
            g[0] += hidden
            if not hidden:
                missed.append({"value": value, "result": safe})
    found = [v for k, v in groups.items() if k != "look-alike"]
    return {"found": sum(v[0] for v in found), "planted": sum(v[1] for v in found), "look_alikes_untouched": groups["look-alike"][0],
            "look_alikes": groups["look-alike"][1], "groups": dict(groups), "missed": missed, "false_alarms": false_alarms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-model", action="store_true")
    args = parser.parse_args()
    finder = LocalFinder(BASE_URL, MODEL) if args.local_model else None
    (ROOT / "results").mkdir(exist_ok=True)
    for cases, name in (("detector_cases", "detectors"), ("blind_cases", "blind"), ("blind_cases_2", "blind-2")):
        result = run(finder, cases)
        name += "-local-model" if args.local_model else ""
        (ROOT / "results" / f"{name}.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
        print(f"{cases}: private values found {result['found']}/{result['planted']}, look-alikes untouched {result['look_alikes_untouched']}/{result['look_alikes']}")
        for group, (ok, total) in result["groups"].items():
            print(f"  {group:18} {ok}/{total}")
        for m in result["missed"]:
            print("  missed:", m["value"], "|", m["result"].replace("\n", " / "))
        for f in result["false_alarms"]:
            print("  false alarm:", f["result"].replace("\n", " / "))
