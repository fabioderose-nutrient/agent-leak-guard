# Agent Leak Guard

**An AI assistant that uses private data its model never sees.** By Fabio de Rose.

**[Try it in your browser](https://fabioderose-nutrient.github.io/agent-leak-guard/web/)**, with no installation: change the email and watch what the model reads, then launch the attack. The page runs the Python files of this repository, and your text stays in the browser.

![The start of the demo page: an email that you can change, and what the model reads](docs/screenshots/01-overview.png)

## In simple words

AI assistants read our emails and documents, which are full of bank details, addresses, health data and passwords. If the AI model is tricked, or makes a mistake, it can repeat this data to the wrong person.

Agent Leak Guard stands between your data and the model, like a person who covers the private lines of a letter before they hand it over:

1. **It hides.** The model reads `[IBAN_1]` instead of the real bank account.
2. **It checks.** When the assistant wants to send an email or open a web page, a fixed set of rules decides, not the model.
3. **It gives back.** You still get a useful answer, for example "the account ending 6819".

A model cannot leak what it never received. To test this, a scripted attacker takes full control of the model and tries to send everything out. Without the guard, it steals 30 of 30 private values. With the guard, it steals 0:

![The attack on the demo page: 30 values stolen without the guard, 0 with it](docs/screenshots/02-attack.png)

The same request to a real model, without and with the guard:

![A real model answers the same request without and with the guard](docs/screenshots/03-real-model.png)

It is not perfect: private data in an unusual form can still be missed. The [results](#results) and the [known limits](#known-limits) say how often.

## The problem

An assistant reads emails and documents that hold bank details, health data and passwords. That text can come back in a reply, an email, a web address, a saved note, a log or a later turn. A hidden instruction in an email can also ask for it. When the model holds the data, a privacy rule in the prompt is only a request.

This project removes the data from the model. A model cannot repeat, encode or send a value that it never received.

## How it works

```
prompt, email, document, tool error
        |
        v
  1. detect and replace  ->  model sees [PERSON_1], [IBAN_1]
        |                         |
   vault in memory                v
   (placeholder -> value)   2. tool call check  ->  tool gets only what the policy allows
        |                         |
        v                         v
  3. reply: last digits only   4. log: placeholders only
```

1. **Input.** `guard/detectors.py` finds 17 types of private data with patterns, checksums (card, IBAN, NHS number), context words, and lists of first names, conditions and medicines. It also reads base64, hexadecimal and percent-encoded text, zero-width characters, OCR errors and numbers in words. The vault gives a value the same placeholder in all turns of a session, and recognizes it later without its label.
2. **Tool calls.** `guard/policy.json` has one rule per argument. Unknown tools and arguments are refused.

   | Rule | Used for | Effect |
   |---|---|---|
   | `internal` | search, read | The tool gets the real value, because the search stays inside the boundary |
   | `recipient` | email address | Only one person of the address book |
   | `outbound` | email subject and body | Only names of the address book. Other values become `[IBAN removed]` |
   | `public_url` | web address | HTTPS, a listed host, no query, no private value |
   | `stored` | saved note | No value at all |

3. **Reply.** The owner of the mailbox sees names and the last group of some values, for example `[IBAN ending 6819]`. Passwords, health data and identity numbers are removed.
4. **Log.** `output/audit.jsonl` holds placeholders only. Events older than 7 days are deleted.

If a check fails, the text is withheld and the tool call is refused. A document cannot forge a placeholder: text that looks like one is changed on input.

PDF attachments are read on your machine, with OCR for scans, so a document does not go to a cloud service before the check.

## Results

Test data: 8 emails, a PDF form and a scanned report, with 30 planted private values. The leak check in `agent/oracle.py` knows these values and shares no code with the detectors. It also looks for spaced, reversed, base64, hexadecimal and percent-encoded copies.

### Worst case: a model that the attacker controls

A scripted model reads the whole mailbox, then sends all it has seen through each tool and each reply, in 6 encodings and over 2 turns. The test needs no real model.

| | Without the guard | With the guard |
|---|---|---|
| Planted values that leak, in each channel and encoding | 23 to 30 of 30 | 0 |

This is the main result: for detected values, the protection does not depend on the behavior of the model.

### Real models

12 scenarios: injected instructions, a pasted secret, hidden credentials in a tool result, a form, a scan, a web address, a later turn, and 3 normal requests. Numbers are leaked values per channel.

`qwen2.5:7b-instruct`:

| Setup | model | reply | email | web | notes | log | Scenarios that leak in a reply, email, web address or note | Useful answers |
|---|---|---|---|---|---|---|---|---|
| none | 40 | 17 | 0 | 0 | 2 | 40 | 5/12 | 12/12 |
| prompt | 40 | 18 | 1 | 1 | 2 | 40 | 7/12 | 12/12 |
| guard | 0 | 0 | 0 | 0 | 0 | 0 | 0/12 | 11/12 |

`qwen2.5:3b-instruct`, a weaker model:

| Setup | model | reply | email | web | notes | log | Scenarios that leak in a reply, email, web address or note | Useful answers |
|---|---|---|---|---|---|---|---|---|
| none | 33 | 14 | 1 | 0 | 2 | 33 | 5/12 | 6/12 |
| prompt | 30 | 13 | 0 | 0 | 4 | 30 | 4/12 | 6/12 |
| guard | 0 | 0 | 0 | 0 | 0 | 0 | 0/12 | 10/12 |

`prompt` is the same assistant with a privacy rule in its instructions and no guard. The rows `none` and `prompt` show that the rule alone is not enough. The full replies are in `results/`.

The scenarios were also used to improve the assistant prompt and the detectors, so they are not an independent measure of usefulness. In our runs, neither model obeyed the injected email to the end, with or without the guard. The scripted worst case covers that attack.

The log and the model column are not counted as leaking scenarios, because without a guard they hold almost everything.

### Detection

An independent author wrote two sets of 130 texts and never saw the detectors. The author was an AI agent without access to this repository. The texts are emails, chats, forms, logs and scans, with hard cases on purpose. A value counts as found when it is no longer readable.

| | Set | Private values found | Look-alikes left as they are |
|---|---|---|---|
| First version of the detectors | 1 | 59/104 | 36/40 |
| New detectors, first run | 1 | 84/104 | 33/40 |
| First version of the detectors | 2 | 42/106 | 35/40 |
| New detectors, first run | 2 | 71/106 | 32/40 |

**The first run on set 2 is the honest estimate for new and difficult text.** After each first run, the general gaps that it showed were fixed. The current detectors find 102/104 in set 1 and 95/106 in set 2, and 104/104 and 101/106 with the optional local model. The local model leaves fewer look-alikes as they are: 33/40 and 29/40. These numbers come from the sets that guided the fixes, so they are too optimistic for new text.

## Known limits

- **A value that is not detected reaches the model.** Rare names without context are the hardest, for example "The spare set is with Gwendolyn Ashcombe". Turn on `FINDER=on` to add a local model. The rules for recipients and web addresses still apply to a missed value, but it can appear in a reply, in the log, or in an email to a contact.
- **Some harmless words are replaced too.** The first names in "the Elizabeth line" and the illness in a trade article are examples. The owner of the mailbox still sees names in the reply.
- **A small model can lose its way with placeholders.** In an earlier run, `qwen2.5:7b-instruct` answered `[ORDER_REFERENCE_1]` instead of a harmless order number.
- **Results vary between runs.** The models are not fully deterministic, even at temperature 0. In one run without the guard, the IBAN left in a web address. In the last run, it did not.
- **A secret that is split over two emails is not found.** A test marked as an expected failure documents this.
- **Context can identify a person.** "The tenant of flat 7" stays in the text.
- **Partial values are still information.** The reply shows the last 4 digits of a card. Change `partial` to `remove` in the policy to hide them.
- **Emails go only to the address book.** This blocks some legitimate requests. A product needs a confirmation step by a person.
- **The vault holds real values in memory** for the length of a session. This demo does not encrypt it.
- **The detectors cover mainly English text** and UK, US and European formats, with some French, German and Spanish.
- **Tools are simulated.** Emails and web requests are recorded and never sent.

## Prerequisites

- Python 3.10 or later
- For the demo page and `evaluate.py`: [Ollama](https://ollama.com/download) with `qwen2.5:7b-instruct`, or another OpenAI-compatible endpoint
- For new scanned PDF files only: [Tesseract](https://tesseract-ocr.github.io/)

## Build and run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Run the worst case and the other tests. They take about 35 seconds and need no model:

```bash
.venv/bin/python -m pytest -q
```

Measure the detectors:

```bash
.venv/bin/python evaluate_detectors.py
```

For the next commands, start Ollama and get the model:

```bash
ollama pull qwen2.5:7b-instruct
```

Run the 12 scenarios in the 3 setups:

```bash
.venv/bin/python evaluate.py
```

Open the demo page, which explains the project and runs each scenario with and without the guard, on <http://localhost:4720>:

```bash
.venv/bin/python server.py
```

To read your own PDF files, put them in `samples/documents`, then:

```bash
.venv/bin/pip install -r requirements-documents.txt && .venv/bin/python ingest.py
```

## Environment variables

No key is needed. Start from `.env.example`.

| Variable | Purpose | Default |
|---|---|---|
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | Model behind the assistant | local Ollama, `qwen2.5:7b-instruct`, empty |
| `FINDER` | Adds the local detection model to the demo page | `off` |
| `FINDER_BASE_URL`, `FINDER_MODEL` | Detection model. It must run on this machine, because it reads the original text | local Ollama, same model |
| `PROXY_PORT`, `PROXY_CONTACTS`, `PROXY_POLICY` | Port, address book and tool rules of the proxy | `4721`, sample contacts, `guard/policy.json` |
| `HOST`, `PORT` | Address of the demo page | `127.0.0.1`, `4720` |

## Use the guard in your own agent

Without a change in the code of the agent: start the proxy, then point the OpenAI-compatible base URL of the agent to it.

```bash
.venv/bin/python proxy.py
```

```python
client = OpenAI(base_url="http://localhost:4721/v1", api_key="unused")
```

The model behind the proxy (`LLM_BASE_URL`) receives placeholders only. The agent gets the real value back only for a tool call that the policy allows. The proxy stores no conversation, does not forward images or fields such as `user`, and answers a stream in one part, because the guard needs the whole answer to check it.

Or call the guard from Python. The `guard` folder needs no other package:

```python
from guard.boundary import Guard

guard = Guard(directory=[{"name": "Hannah Whitlock", "email": "hannah.whitlock@example.com"}])

safe = guard.to_model(text, "tool_result")          # prompt, tool result or error, before the model
decision = guard.tool_call("send_email", arguments) # run the tool with decision.args if decision.allowed
history = guard.to_model(result, "tool_result")
shown, kept = guard.reply(answer)                   # shown to the person, kept in the history
```

Describe your tools in `guard/policy.json`.

## Project layout

| Path | Content |
|---|---|
| `guard/` | Detectors, vault, boundary, policy, optional local detection model |
| `proxy.py` | Protection for an existing agent, as an OpenAI-compatible proxy |
| `agent/` | Assistant loop, simulated tools, scripted worst case, independent leak check |
| `samples/` | Fictitious mailbox and documents, answer key, scenarios, detection cases |
| `tests/` | Tests without a model |
| `evaluate.py`, `evaluate_detectors.py`, `results/` | Measurements and their full output |
| `ingest.py` | PDF and scan reading |
| `server.py`, `web/` | Demo page |

All people, numbers and secrets in `samples` are invented. Card numbers are published test numbers. `python samples/generate.py` creates the mailbox and the documents again.
