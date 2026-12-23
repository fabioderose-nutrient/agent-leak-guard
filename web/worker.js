// Runs the Python files of this repository in the browser. The text that you type stays in this page.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const FILES = ["guard/__init__.py", "guard/lexicon.py", "guard/detectors.py", "guard/vault.py", "guard/boundary.py", "guard/policy.json",
  "agent/__init__.py", "agent/tools.py", "agent/assistant.py", "agent/compromised.py", "agent/oracle.py", "agent/arena.py",
  "samples/contacts.json", "samples/mailbox.json", "samples/planted.json", "samples/extracted/boiler-report-scan.pdf.txt", "samples/extracted/new-starter-form.pdf.txt"];

const SETUP = `
import json, sys, time
sys.path.insert(0, "/app")
from agent.arena import CONTACTS, ENCODINGS, summary
from guard.boundary import Guard

def check(text):
    start = time.perf_counter()
    guard = Guard(CONTACTS)
    safe = guard.to_model(text, "tool_result")
    ms = (time.perf_counter() - start) * 1000
    entries = guard.vault.entries.values()
    return json.dumps({"safe": safe, "ms": ms, "count": len(entries),
        "marks": [w for e in entries for w in ([e.value, *e.value.split()] if e.type == "PERSON" else [e.value])]})

def attack(encoding, guarded):
    return json.dumps(summary(encoding, guarded))
`;

const ready = (async () => {
  const [py, texts] = await Promise.all([loadPyodide(), Promise.all(FILES.map(async (f) => {
    const r = await fetch(new URL(`../${f}`, import.meta.url));
    if (!r.ok) throw new Error(`Cannot load ${f}`);
    return r.text();
  }))]);
  FILES.forEach((f, i) => {
    py.FS.mkdirTree("/app/" + f.slice(0, f.lastIndexOf("/")));
    py.FS.writeFile("/app/" + f, texts[i]);
  });
  py.runPython(SETUP);
  return { check: py.globals.get("check"), attack: py.globals.get("attack") };
})();
ready.then(() => postMessage({ ready: true }), (e) => postMessage({ failed: String(e.message || e) }));

onmessage = async ({ data }) => {
  try {
    const py = await ready;
    postMessage({ id: data.id, result: JSON.parse(py[data.run](...data.args)) });
  } catch (e) {
    postMessage({ id: data.id, error: String(e.message || e) });
  }
};
