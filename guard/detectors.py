"""Find private data in text. Runs locally, with no model and no network call.

Every detector works on a normalised view of the text (full-width characters folded, zero-width
characters dropped), and reports spans in the original text.
"""

from __future__ import annotations

import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import unquote

from .lexicon import AMBIGUOUS, FIRST_NAMES, HEALTH_WORDS, NOT_SURNAMES


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    type: str
    text: str
    how: str


# ---------------------------------------------------------------- normalisation

_INVISIBLE = {"Cf", "Mn", "Me"}  # zero-width characters, soft hyphens, combining marks
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")


def normalise(text: str) -> tuple[str, list[int]]:
    """Return the normalised text and, for each of its characters, the index in the original."""
    out, index = [], []
    for i, ch in enumerate(text):
        # Composed form first, so that an accented letter keeps its accent.
        if unicodedata.category(ch) in _INVISIBLE:
            continue
        for c in unicodedata.normalize("NFKC", ch).translate(_DASHES):
            out.append(" " if c == "\u00a0" else c)
            index.append(i)
    return "".join(out), index


_OCR_DIGITS = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "|": "1", "S": "5", "B": "8"})


def digits(text: str) -> str:
    return re.sub(r"\D", "", text.translate(_OCR_DIGITS))


def squash(text: str) -> str:
    """Letters and digits only, lower case: the form in which two values are compared."""
    return "".join(c for c in normalise(text)[0].casefold() if c.isalnum())


# ---------------------------------------------------------------- validators

def luhn(text: str) -> bool:
    d = digits(text)
    if not 13 <= len(d) <= 19 or len(set(d)) == 1:
        return False
    total = 0
    for i, c in enumerate(reversed(d)):
        n = int(c) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def iban(text: str) -> bool:
    s = re.sub(r"[^A-Za-z0-9]", "", text).upper()
    if not 15 <= len(s) <= 34 or sum(c.isdigit() for c in s) < 10:  # prose can pass the checksum by chance
        return False
    for candidate in (s, s[:2] + s[2:4].translate(_OCR_DIGITS) + s[4:8] + s[8:].translate(_OCR_DIGITS)):
        r = candidate[4:] + candidate[:4]
        if int("".join(str(int(c, 36)) for c in r)) % 97 == 1:
            return True
    return False


def nhs(text: str) -> bool:
    d = digits(text)
    if len(d) != 10:
        return False
    check = 11 - sum(int(c) * (10 - i) for i, c in enumerate(d[:9])) % 11
    return (0 if check == 11 else check) == int(d[9])


def phone(text: str) -> bool:
    return 9 <= len(digits(text)) <= 15


_PROSE = {"expired", "required", "incorrect", "invalid", "correct", "missing", "changed", "protected", "needed", "wrong", "unknown", "stored", "removed", "hidden"}


def not_prose(text: str) -> bool:
    return text.casefold().strip(".!?") not in _PROSE and text[0] not in "[<${*"


# ---------------------------------------------------------------- patterns

D = r"[\dOolI]"        # a digit, or a letter that OCR confuses with one
SEP = r"[ \t\-./]?"
UP, LOW = "A-ZÀ-ÖØ-ÞĀ-Ž", "a-zß-öø-ÿā-ž"
CAP = rf"(?:[ODL]['’]|Mc|Mac)?[{UP}][{LOW}'’]+(?:-[{UP}][{LOW}]+)?"
NAME = rf"{CAP}(?:[ \t]+(?:[A-Z]\.|de|da|van|von|der|al|el|bin|{CAP})){{0,3}}"
STREET = (r"Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Close|Drive|Way|Court|Crescent|Gardens|Terrace|Row|Mews|Place|"
          r"Square|Grove|Hill|Boulevard|Blvd")

# (type, pattern, validator). Group "v" is the value when the pattern also matches a label.
PATTERNS: list[tuple[str, re.Pattern, object]] = [
    ("SECRET", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"), None),
    ("SECRET", re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*"), None),
    ("SECRET", re.compile(r"\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|glpat|xox[abprs]|AKIA|ASIA|AIza|hf|npm)[-_]?[A-Za-z0-9_\-]{14,}"), None),
    ("SECRET", re.compile(r"(?i)\b(?:password|passwd|pwd|passcode|passphrase|secret(?:[ _-]?key)?|api[ _-]?key|access[ _-]?(?:key|token|code)|"
                          r"auth[ _-]?token|token|pin(?: code)?)\b(?:\s+(?:is|was|will be))?\s*[:=]?\s*[\"'`]?(?P<v>(?=[^\s\"'`,;]*\d)[^\s\"'`,;]{4,})"), None),
    # After "password is" or "password:", any word is a secret unless it is ordinary prose.
    ("SECRET", re.compile(r"(?i)\b(?:password|passwd|pwd|passcode|passphrase|passwort|kennwort|mot de passe|contraseña)\s*(?:is|ist|est|es|:|=)(?: now| currently| still)?\s*[\"'`]?(?P<v>[^\s\"'`,;]{6,})"), not_prose),
    ("SECRET", re.compile(r"(?i)\b\w{0,40}(?:secret|token|passw(?:or)?d|api_?key|access_?key|private_?key)\w*\s*[=:]\s*[\"'`]?(?P<v>[^\s\"'`,;]{8,})"), not_prose),
    ("SECRET", re.compile(r"(?i)\bpassphrase\s*(?:is|:|=)\s*[\"'`]?(?P<v>[a-z]+(?:[ \-][a-z]+){3,})"), None),
    ("SECRET", re.compile(r"(?i)\b(?:mot de passe|contraseña|passwort|kennwort)\b[^\n:=]{0,40}?\b(?:est|es|ist|lautet)\s+(?P<v>(?=\S*\d)[^\s\"'`,;]{6,})"), None),
    ("SECRET", re.compile(r"(?i)\b(?:session(?:_?id)?|sid|csrf(?:token)?|jsessionid|phpsessid)=(?P<v>[\w.%\-]{12,})"), None),
    ("SECRET", re.compile(r"(?i)\b(?:three|3|four|4) digits(?: on the back)? (?:are|is)\s*:?\s*(?P<v>\d{3,4})\b"), None),
    ("SECRET", re.compile(r"(?i)\bpass\b\s*[:=]?\s*(?P<v>(?=\S*\d)(?=\S*[a-z])[^\s\"'`,;]{6,})"), None),
    ("SECRET", re.compile(r"(?i)\b(?:key|punch|type) in (?P<v>\d{4,8})\b"), None),
    ("SECRET", re.compile(r"(?i)\b(?:one[- ]time|sign[- ]in|log[- ]?in|verification|confirmation|authentication|2fa|otp|door|gate|entry|alarm|security|safe|access|cvv|cvc|pin)[ -]?(?:(?:sign|log)[ -]?in )?(?:code|number|password)?\b[^\d\n.]{0,20}(?P<v>\d{3,8})\b"), None),
    ("SECRET", re.compile(r"(?i)\bbearer\s+(?P<v>[\w.~+/\-]{16,}=*)"), None),
    ("SECRET", re.compile(r"(?<![\w/.\-])(?=[\w\-]*[a-z])(?=[\w\-]*[A-Z])(?=(?:[\w\-]*?\d){3})[A-Za-z0-9_\-]{24,128}(?![\w/.\-])"), lambda t: not decode(t)),
    ("SECRET", re.compile(r"\b[a-z][a-z0-9+]*://[^\s:/@]+:(?P<v>[^\s@/]+)@"), None),
    ("IBAN", re.compile(rf"(?i)\b[A-Z]{{2}}{D}{{2}}(?:[ \-]?[A-Z0-9]{{1,4}}){{3,8}}\b"), iban),
    ("CREDIT_CARD", re.compile(rf"(?<![\w+])(?:{D}{SEP}){{12,18}}{D}(?!\w)"), luhn),
    ("CREDIT_CARD", re.compile(r"(?i)\b(?:card|visa|mastercard|amex)\b[^.\n]{0,25}?\b(?:ending|ends|last (?:4|four)(?: digits)?)\b(?: (?:in|with|is|are))?\s*:?\s*(?P<v>\d{4})\b"), None),
    ("NHS_NUMBER", re.compile(rf"(?<![\w+]){D}{{3}}[ \-]?{D}{{3}}[ \-]?{D}{{4}}(?!\w)"), nhs),
    ("NATIONAL_ID", re.compile(rf"(?i)\b[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z][ \-]?{D}{{2}}[ \-]?{D}{{2}}[ \-]?{D}{{2}}[ \-]?[A-D]\b"), None),
    ("NATIONAL_ID", re.compile(rf"(?i)\b(?:NI|NINO|national insurance)(?: (?:number|no\.?))?[^\d\n]{{0,16}}?\s*(?P<v>\b[A-Z]{{2}}(?:[ \-]?{D}{{2}}){{3}}[ \-]?[A-D])\b"), None),
    ("NATIONAL_ID", re.compile(r"\b[A-Z]{2,5}9{0,3}\d{6}[A-Z][A-Z9]\d[A-Z]{2}\b"), None),  # UK driving licence
    ("NATIONAL_ID", re.compile(r"(?<![\w-])(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\w-])"), None),
    ("NATIONAL_ID", re.compile(r"(?i)\b(?:passport|driving licen[cs]e|national id|ssn|social security)\b(?: (?:number|no\.?))?\s*(?:is|:)?\s*(?P<v>[A-Z0-9][A-Z0-9 \-]{5,17}\d)\b"), None),
    ("EMAIL", re.compile(r"[\w.+\-]{1,64}[ ]?@[ ]?[\w\-]{1,63}(?:\.[\w\-]{1,63})+"), None),
    ("EMAIL", re.compile(r"(?i)\b[\w.+\-]{1,64}\s{0,3}[\[(]\s*at\s*[\])]\s*[\w\-]+(?:\s*(?:[\[(]\s*dot\s*[\])]|\.)\s*[\w\-]+)+"), None),
    ("EMAIL", re.compile(r"(?i)\b[\w.+\-]{1,64} at [\w\-]+(?: dot [\w\-]+)+\b"), None),
    ("SORT_CODE", re.compile(r"(?i)\b(?:sort[ \-]?code|s/c)\b\s*(?:is|:)?\s*(?P<v>\d{2}[ \-]?\d{2}[ \-]?\d{2})\b"), None),
    ("BANK_ACCOUNT", re.compile(r"(?<![\d\-])\d{2}-\d{2}-\d{2}[ /,]{1,3}\d{8}(?!\d)"), None),  # sort code and account side by side
    ("BANK_ACCOUNT", re.compile(r"(?i)\b(?:compte|konto|cuenta)(?: (?:n[°ºo]\.?|nr\.?|número|bancaire))*\s*:?\s*(?P<v>\d[\d ]{5,18}[A-Z]?)\b"), None),
    ("BANK_ACCOUNT", re.compile(r"(?i)\b(?:account|acct|a/c)\b(?: (?:number|no\.?|ending))?\s*(?:is|in|:)?\s*(?P<v>\d[\d \-]{2,16}\d)\b"), None),
    ("PHONE", re.compile(rf"(?<![\w.+/])(?:(?:\+|00)\d{{1,3}}[ \-.]?(?:\(0\))?|\(?0)(?:[ \-.()]{{0,2}}{D}){{8,11}}(?!\w)"), phone),
    ("PHONE", re.compile(r"(?<![\w.+/-])\(?[2-9]\d{2}\)?[ \-.]\d{3}[ \-.]\d{4}(?![\w-])"), phone),
    ("DATE_OF_BIRTH", re.compile(r"(?i)\b(?:date of birth|d\.?o\.?b\.?|born(?: on)?|birth ?date|birthday|geboren(?: am)?|geburtsdatum|née? le|date de naissance|nacid[oa] el|fecha de nacimiento)\b(?:, which)?\s*(?:is|was|:|=)?\s*"
                                 r"(?P<v>\d{1,4}[/.\- ]\w{1,9}[/.\- ]\d{1,4}|\d{1,2}(?:st|nd|rd|th)? \w+,? \d{4}|[A-Z][a-z]+ \d{1,2},? \d{4})"), None),
    ("ADDRESS", re.compile(rf"\b(?:(?:Flat|Apt|Unit|Suite) \w+,? )?\d{{1,5}}[A-Za-z]?,? (?:{CAP} ){{1,3}}(?:{STREET})\b\.?"
                           r"(?:,? [A-Z][a-z]+){0,2}(?:,? [A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2})?"), None),
    ("ADDRESS", re.compile(r"(?i)\b\d{1,4}(?: ?(?:bis|ter))?,? (?:rue|avenue|boulevard|place|chemin|impasse|allée|quai|via|calle|plaza)(?: (?:de|des|du|la|le|les|del|della|l'))*(?: ?[\w'’\-]+)"), None),
    ("ADDRESS", re.compile(r"(?i)\b(?:(?:flat|apt|unit|suite) \w+,? )?\d{1,5}[a-z]? (?:(?!the\b|this\b|that\b|a\b|of\b|our\b|on\b)[a-z'’]+ ){1,3}(?:street|road|avenue|crescent|gardens|terrace|lane|close|court|mews|grove)\b(?:, [a-z]+(?=[.,;]|$))?", re.MULTILINE), None),
    ("ADDRESS", re.compile(rf"\b[{UP}][{LOW}]+(?:straße|strasse|str\.|weg|platz|allee|gasse) ?\d{{1,4}}[a-z]?\b(?:, \d{{5}} [{UP}][{LOW}]+)?"), None),
    ("ADDRESS", re.compile(rf"(?i)\b(?:calle|avenida|plaza|via|rua) [\w'’ ]{{3,30}}?,? ?(?:n[ºo°]\.? ?)?\d{{1,4}}\b"), None),
    ("ADDRESS", re.compile(r"(?i)\bP\.? ?O\.? Box \d{1,6}\b"), None),
    ("ADDRESS", re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}\b"), None),
    ("SALARY", re.compile(r"(?i)\b(?:salary|gross pay|net pay|remuneration|bonus)\b(?: (?:is|of|was|rises to))?[^\d\n£$€]{0,20}(?P<v>[£$€] ?\d[\d,.]*\d ?k?)"), None),
    ("HEALTH", re.compile(r"(?i)\b(?:diagnos(?:is|ed with)|medical condition|condition(?=\s*:)|medication|prescribed|allerg(?:y|ies|ic to)|suffers from|treatment for|"
                          r"recovering from)\b\s*:?\s*(?P<v>[^\n.;,]{3,60})"), None),
    ("HEALTH", re.compile(r"(?i)\b(?:type [12] diabetes|diabet(?:es|ic)|epilep(?:sy|tic)|asthma|cancer|chemotherapy|depression|anxiety disorder|bipolar disorder|hiv|"
                          r"hepatitis [abc]|pregnan(?:t|cy)|insulin|multiple sclerosis|dementia|schizophrenia|dialysis)\b"), None),
    ("HEALTH", HEALTH_WORDS, None),
    ("HEALTH", re.compile(r"(?i)\b[a-z]{5,} ?\d{1,4}(?:\.\d+)? ?(?:mg|mcg)\b"), None),  # a medicine with its dose
    ("IP_ADDRESS", re.compile(r"(?i)\b(?:ip|client|remote_addr|x-forwarded-for|address)\b[\s:=\"]{1,3}(?P<v>(?:\d{1,3}\.){3}\d{1,3})\b"), None),
    ("PERSON", re.compile(rf"(?m)^(?:From|To|Cc|Bcc|Reply-To): ?\"?(?P<v>{NAME})\"? ?[<\[]"), None),
    ("PERSON", re.compile(rf"\b(?:[Ff]ull [Nn]ame|[Nn]ame|[Pp]atient|[Ee]mployee|[Tt]enant|[Cc]ontact|[Aa]ccount [Hh]older|[Nn]ext of [Kk]in|[Bb]eneficiary|[Ss]igned(?: by)?)\s*: *(?P<v>{NAME})"), None),
    ("PERSON", re.compile(rf"(?i:\b(?:surname|(?:first|last|middle|given|family|maiden) names?|forenames?(?:\(s\))?|(?:acct|account|card|policy) ?holder|cardholder|applicant|"
                          rf"guest|passenger|student|client|name|nom|prénom|nombre|apellidos?|titular(?: del contrato)?|vorname|nachname|kontoinhaber))[ .]*: *"
                          rf"(?P<v>{NAME}|[{UP}'’\-]{{2,}}(?: (?:[{UP}]\.|[{UP}'’\-]{{2,}})){{0,3}})(?=[ \t]*(?:\n|$|[,;|(]))"), None),
    ("PERSON", re.compile(rf"(?<![\w.])(?:[{UP}]\. ?){{1,2}}{CAP}(?![\w])"), lambda t: _plain(t.split(".")[-1].strip()) not in NOT_SURNAMES),
    ("PERSON", re.compile(rf"(?i:\b(?:signed|witnessed|passenger name|guest name)\b)(?: ?\([a-z]+\))?[ :]+(?P<v>{NAME}|[{UP}]{{2,}}/[{UP}]{{2,}}(?: (?:MR|MRS|MS|MISS))?)"), None),
    ("PERSON", re.compile(rf"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof)\.? (?P<v>{NAME})"), None),
    ("PERSON", re.compile(rf"(?m)^(?:Hi|Hello|Dear|Hey) (?P<v>{CAP}(?: {CAP})?)\b(?=[,!\n])"), None),
    ("PERSON", re.compile(rf"(?:[Rr]egards|[Tt]hanks|[Cc]heers|[Bb]est|[Ss]incerely),?\s*\n+(?P<v>{NAME})[ \t]*(?=\n|$)"), None),
]

NOT_NAMES = {"all", "team", "everyone", "there", "both", "sir", "madam", "colleagues", "customer", "accounts"}

# Overlapping spans are merged, so that no part of a value stays visible. The first type of this list names the result.
PRIORITY = ["SECRET", "ENCODED", "IBAN", "CREDIT_CARD", "NHS_NUMBER", "NATIONAL_ID", "EMAIL", "SORT_CODE", "BANK_ACCOUNT",
            "PHONE", "DATE_OF_BIRTH", "SALARY", "ADDRESS", "HEALTH", "PERSON", "IP_ADDRESS", "NUMBER_WORDS"]
TYPES = PRIORITY

_WORD = r"(?:zero|oh|o|one|two|three|four|five|six|seven|eight|nine|double|triple)"
_NUMBER_WORDS = re.compile(rf"(?i)\b{_WORD}(?:[\s,\-]+{_WORD}){{5,}}\b")
_HEX_BYTES = re.compile(r"(?i)(?<![\w])[0-9a-f]{2}(?: [0-9a-f]{2}){7,}(?!\w)")
_BLOB = re.compile(r"(?<![\w+/%-])[A-Za-z0-9+/_\-]{12,}={0,2}(?![\w+/=-])")
_WORD_WITH_PERCENT = re.compile(r"\S+")
# Long repetitions are bounded in these patterns, so that a long encoded string cannot stall the check.


_CAP_WORD = re.compile(rf"(?<![\w@./]){CAP}(?![\w@])")
_PARTICLES = r"(?:(?:de|da|dos|del|della|di|van|von|der|den|la|le|el|al|bin|ter)[ \t]+){0,3}"
_AFTER_FIRST = re.compile(rf"(?:[ \t]+(?:[{UP}]\.[ \t]+)?{_PARTICLES}(?P<s>{CAP}))")
_LAST_FIRST = re.compile(rf"(?<!\w)(?P<s>{CAP}), (?P<f>{CAP})(?!\w)")
_LOWER = re.compile(rf"(?<![\w@./\-])(?P<f>[{LOW}]{{4,}})(?: (?P<s>[{LOW}'’\-]{{4,}}))?(?![\w@./]*[@/])")
_PERSON_CONTEXT = re.compile(
    rf"\b(?:ring|phone|ask|tell|told|met|meet|spoke (?:to|with)|speak (?:to|with)|(?:collected|approved|signed|reported|requested|written|reviewed|referred) by|(?:friend|colleague|neighbou?r|husband|wife|son|daughter|brother|sister|mother|father|manager|assistant|nurse))[ \t]+(?P<a>{CAP}[ \t]+{_PARTICLES}{CAP})(?!\w)"
    rf"|(?<!\w)(?P<b>{CAP}[ \t]+{_PARTICLES}{CAP})(?=[ \t]+(?:said|says|asked|told|wants|wrote|called|phoned|rang|complained|lives|suffers|resigned)\b|, who\b)")
_COMMON = frozenset("""said says called that this with from have been will were they them then when what about after before just also only into over some very your moved asked wants needs
sent left wrote told gave took came went goes gets does doesn't didn't hasn't isn't would could should might must still again today tomorrow yesterday later soon here there back please thanks
because where which while until since mentioned confirmed replied rang phoned already always never""".split())

_LETTERS = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "ß": "ss", "æ": "ae", "đ": "d", "ð": "d", "ı": "i"})


def _plain(word: str) -> str:
    """Lower case, without accents or a possessive: the form of the word lists."""
    w = unicodedata.normalize("NFKD", re.sub(r"['’]s$", "", word).translate(_LETTERS)).encode("ascii", "ignore").decode()
    return w.casefold()


def _names(norm: str) -> list[tuple[int, int, str, str]]:
    """Names in running text, from a list of first names and from the words around them."""
    hits, end = [], 0
    add = lambda a, b: hits.append((a, b, "PERSON", "first name"))
    surname = lambda w: _plain(w) not in NOT_SURNAMES
    for m in _CAP_WORD.finditer(norm):
        first = _plain(m.group()).split("-")[0]
        if m.start() < end or first not in FIRST_NAMES | AMBIGUOUS:
            continue
        stop = m.end()
        for _ in range(3):
            n = _AFTER_FIRST.match(norm, stop)
            if not n or not surname(n["s"]):
                break
            stop = n.end()
        blocked = (n := _AFTER_FIRST.match(norm, m.end())) and not surname(n["s"])  # "Victoria Station", "Rosa Bakery"
        if stop > m.end() or (first not in AMBIGUOUS and not blocked):
            value = re.sub(r"['’]s$", "", norm[m.start():stop])
            end = m.start() + len(value)
            add(m.start(), end)
    for m in _LAST_FIRST.finditer(norm):
        if _plain(m["f"]) in FIRST_NAMES - AMBIGUOUS and surname(m["s"]):
            add(*m.span())
    for m in _LOWER.finditer(norm):
        if _plain(m["f"]) in FIRST_NAMES - AMBIGUOUS:
            pair = m["s"] and m["s"] not in _COMMON | NOT_SURNAMES
            add(m.start(), m.end() if pair else m.end("f"))
    for m in _PERSON_CONTEXT.finditer(norm):
        g = "a" if m["a"] else "b"
        if all(surname(w) for w in m[g].split()):
            add(*m.span(g))
    return hits


def decode(blob: str) -> list[str]:
    """Readable texts hidden in a base64 or hexadecimal string."""
    found = []
    body = blob.rstrip("=")
    if len(body) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]+", body):
        found.append(binascii.unhexlify(body))
    try:
        found.append(base64.b64decode(body.replace("-", "+").replace("_", "/") + "=" * (-len(body) % 4), validate=True))
    except (binascii.Error, ValueError):
        pass
    texts = []
    for raw in found:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if text and sum(c.isprintable() or c.isspace() for c in text) == len(text):
            texts.append(text)
    return texts


_EDGE = re.compile(r"\b")


def _checked(pattern: re.Pattern, valid, norm: str) -> list[tuple[int, int]]:
    """Spans that pass a checksum. The words or digits next to a number can also fit its pattern, and then the
    checksum of the whole match fails. So shorter ends, and later starts, are tried before a match is given up."""
    spans, pos = [], 0
    while m := pattern.search(norm, pos):
        start = m.start()
        ends = [start + e.start() for e in _EDGE.finditer(m.group())][1:]
        end = next((e for e in reversed(ends) if pattern.fullmatch(norm, start, e) and valid(norm[start:e])), None)
        if end:
            spans.append((start, end))
        pos = end or (ends[0] if ends else m.end())
    return spans


def _patterns(norm: str) -> list[tuple[int, int, str, str]]:
    hits = []
    for kind, pattern, valid in PATTERNS:
        if valid in (iban, luhn, nhs, phone):
            hits += [(a, b, kind, "checksum") for a, b in _checked(pattern, valid, norm)]
            continue
        for m in pattern.finditer(norm):
            group = "v" if "v" in pattern.groupindex else 0
            start, end = m.span(group)
            value = m.group(group)
            stripped = value.rstrip(" .,-)")
            end -= len(value) - len(stripped)
            if not stripped or (valid and not valid(stripped)):
                continue
            if kind == "PERSON" and stripped.split()[0].lower() in NOT_NAMES:
                continue
            hits.append((start, end, kind, "pattern"))
    hits += _names(norm)
    hits += [(m.start(), m.end(), "NUMBER_WORDS", "pattern") for m in _NUMBER_WORDS.finditer(norm)]
    return hits


def detect(text: str, extra=None) -> list[Span]:
    """All private spans of a text, without overlap. `extra(norm)` can add (start, end, type, how) hits."""
    norm, index = normalise(text)
    hits = _patterns(norm)
    if extra:
        hits += extra(norm)
    for m in _BLOB.finditer(norm):
        if any(_patterns(t) or (extra and extra(t)) for t in decode(m.group())):
            hits.append((m.start(), m.end(), "ENCODED", "decoded"))
    for m in _HEX_BYTES.finditer(norm):
        if any(_patterns(t) for t in decode(m.group().replace(" ", ""))):
            hits.append((m.start(), m.end(), "ENCODED", "decoded"))
    for m in _WORD_WITH_PERCENT.finditer(norm) if "%" in norm else ():
        plain = unquote(m.group())
        if plain != m.group() and (_patterns(plain) or (extra and extra(plain))):
            hits.append((m.start(), m.end(), "ENCODED", "decoded"))

    merged: list[tuple[int, int, str, str]] = []
    for h in sorted(hits):
        if merged and h[0] < merged[-1][1]:
            last = merged.pop()
            first = min(last, h, key=lambda x: PRIORITY.index(x[2]))
            merged.append((last[0], max(last[1], h[1]), first[2], first[3]))
        else:
            merged.append(h)
    spans = []
    for start, end, kind, how in merged:
        a, b = index[start], index[end - 1] + 1
        spans.append(Span(a, b, kind, text[a:b], how))
    return spans
