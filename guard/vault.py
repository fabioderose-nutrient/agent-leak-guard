"""Session vault: swaps private values for placeholders such as [IBAN_1], and keeps the mapping in memory."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .detectors import TYPES, detect, normalise, squash
from .lexicon import AMBIGUOUS

_LOOKS_LIKE_PLACEHOLDER = re.compile(r"\[\s*((?:" + "|".join(TYPES) + r")_\d+)\s*\]")
_PLACEHOLDER = re.compile(r"\[?\b((?:" + "|".join(TYPES) + r")_\d+)\b\]?")
# Values of these types are also searched on their own, without the label that gave them away.
_REMEMBER_MIN = {"PERSON": 3, "SALARY": 4, "HEALTH": 5}


@dataclass
class Entry:
    token: str
    type: str
    value: str
    seen_in: set[str] = field(default_factory=set)


class Vault:
    def __init__(self, directory: list[dict] | None = None, finder=None):
        self.entries: dict[str, Entry] = {}
        self._by_value: dict[tuple[str, str], str] = {}
        self._known: list[tuple[re.Pattern, str, str]] = []
        self.finder = finder  # optional local model that adds hits
        self.directory = {p["email"].casefold(): p["name"] for p in directory or []}
        self._directory_names = {squash(p["name"]) for p in directory or []}
        for person in directory or []:
            self._remember("PERSON", person["name"])

    # ---- detection of values already seen

    def _remember(self, kind: str, value: str) -> None:
        values = [value]
        if kind == "PERSON":
            values += [p for p in re.split(r"\s+", value) if len(p) > 2 and p[0].isupper() and p.casefold() not in AMBIGUOUS]
        for v in values:
            chars = [c for c in normalise(v)[0] if c.isalnum()]
            if len(chars) < _REMEMBER_MIN.get(kind, 6):
                continue
            body = r"[\s\-./()]*".join(map(re.escape, chars)) if kind != "PERSON" else re.escape(normalise(v)[0])
            flags = 0 if kind == "PERSON" else re.IGNORECASE
            self._known.append((re.compile(rf"(?<!\w){body}(?!\w)", flags), kind, "known"))
            if kind not in ("PERSON", "HEALTH", "SALARY"):
                self._known.append((re.compile(rf"(?<!\w){r'[^A-Za-z0-9]*'.join(map(re.escape, reversed(chars)))}(?!\w)", flags), kind, "reversed"))

    def _known_hits(self, norm: str) -> list[tuple[int, int, str, str]]:
        return [(m.start(), m.end(), kind, how) for p, kind, how in self._known for m in p.finditer(norm)]

    # ---- tokenise and render

    def _token(self, kind: str, value: str, source: str) -> str:
        key = (kind, squash(value) or value)
        token = self._by_value.get(key)
        if token is None and kind == "PERSON":  # "Hannah" and "Hannah Whitlock" are the same person
            part = value.casefold()
            token = next((e.token for e in self.entries.values() if e.type == "PERSON" and part in e.value.casefold().split()), None)
        if token is None:
            if kind == "PERSON":  # give the full directory name when only a part is written
                full = [n for n in self.directory.values() if value in n.split()]
                if len(full) == 1:
                    return self._token(kind, full[0], source)
            token = f"{kind}_{1 + sum(e.type == kind for e in self.entries.values())}"
            self.entries[token] = Entry(token, kind, value)
            self._by_value[key] = token
            self._remember(kind, value)
        self.entries[token].seen_in.add(source)
        return token

    def tokenise(self, text: str, source: str) -> tuple[str, list[str]]:
        """Replace every private value by its placeholder. Returns the text and the placeholders used."""
        if source not in ("reply", "tool_args"):  # a document must not be able to forge a placeholder
            text = _LOOKS_LIKE_PLACEHOLDER.sub(r"(\1)", text)
        used: list[str] = []
        # Second pass: a value learned at the end of a text may also stand, without a label, before it.
        for attempt in range(2):
            extra = self._known_hits
            if self.finder and attempt == 0 and source not in ("reply", "tool_args"):
                model_hits = self.finder(text)
                extra = lambda norm: self._known_hits(norm) + _locate(model_hits, norm)
            out, last = [], 0
            for s in detect(text, extra):
                if _PLACEHOLDER.fullmatch(s.text.strip()):
                    continue
                token = self._token(s.type, s.text, source)
                used.append(token)
                out += [text[last:s.start], f"[{token}]"]
                last = s.end
            text = "".join(out) + text[last:]
        return text, list(dict.fromkeys(used))

    def tokens_in(self, text: str) -> list[Entry]:
        return [self.entries[m] for m in dict.fromkeys(_PLACEHOLDER.findall(text)) if m in self.entries]

    def render(self, text: str, show) -> str:
        """Replace each placeholder by `show(entry)`."""
        return _PLACEHOLDER.sub(lambda m: show(self.entries[m.group(1)]) if m.group(1) in self.entries else m.group(0), text)

    def in_directory(self, entry: Entry) -> bool:
        if entry.type == "EMAIL":
            return re.sub(r"\s", "", entry.value).casefold() in self.directory
        return entry.type == "PERSON" and squash(entry.value) in self._directory_names


def _locate(values: list[tuple[str, str]], norm: str) -> list[tuple[int, int, str, str]]:
    return [(m.start(), m.end(), kind, "local model") for kind, v in values
            for m in re.finditer(rf"(?<!\w){re.escape(normalise(v)[0])}(?!\w)", norm)]


# ---------------------------------------------------------------- what a person may see

LABELS = {"SECRET": "secret", "ENCODED": "encoded private data", "IBAN": "IBAN", "CREDIT_CARD": "card number", "NHS_NUMBER": "NHS number",
          "NATIONAL_ID": "national ID", "EMAIL": "email address", "SORT_CODE": "sort code", "BANK_ACCOUNT": "bank account", "PHONE": "phone number",
          "DATE_OF_BIRTH": "date of birth", "SALARY": "pay amount", "ADDRESS": "address", "HEALTH": "health information", "PERSON": "name",
          "IP_ADDRESS": "IP address", "NUMBER_WORDS": "number in words"}


def removed(entry: Entry) -> str:
    return f"[{LABELS[entry.type]} removed]"


def partial(entry: Entry) -> str:
    """Keep only the last logical group, as in the partial redaction rules for documents."""
    v = re.sub(r"\s", "", entry.value)
    if entry.type in ("IBAN", "CREDIT_CARD", "PHONE") and len(v) >= 9:
        return f"[{LABELS[entry.type]} ending {v[-4:]}]"
    if entry.type == "EMAIL" and "@" in v:
        return f"[email address at {v.rsplit('@', 1)[1]}]"
    return removed(entry)
