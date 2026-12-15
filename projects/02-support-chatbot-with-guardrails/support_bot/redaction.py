"""Deterministic PII redaction: e-mail, phone, Swedish personnummer (Luhn), cued names.

No LLM is involved. Patterns are conservative: we mask anything that looks like PII even if
Luhn fails, because an invalid-looking number can still be a real identifier that should not
leave the user's device. Luhn is only used for *classification*, not as the sole protection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Swedish phone: +46 / 0046 / 0, area code, then 5-8 digits with optional spaces or dashes.
_PHONE = re.compile(r"(?<!\w)(?:\+46|0046|0)[\s\-]?\(?\d{1,3}\)?(?:[\s\-]?\d){5,8}(?!\d)")
# Swedish personnummer: YYMMDD-XXXX, YYMMDD+XXXX (100+), YYYYMMDDXXXX, YYMMDDXXXX, YYYYMMDD-XXXX
_PNR = re.compile(r"(?<!\d)(19|20)?\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])[\-+ ]?\d{4}(?!\d)")
# Names only after an explicit cue ("jag heter", "mvh", ...): free-text NER is out of scope.
_NAME_WORD = r"[A-ZÅÄÖÉ][a-zåäöéü]+"
_NAME = re.compile(
    r"(?i:\b(?:jag heter|mitt namn är|namn:|my name is|name:|mvh|med vänlig hälsning"
    r"|hälsningar|regards|best regards|sincerely)[,:]?\s+)"
    rf"({_NAME_WORD}(?:[\s\-]{_NAME_WORD}){{0,2}})"
)

MASK_EMAIL = "[REDACTED_EMAIL]"
MASK_PHONE = "[REDACTED_PHONE]"
MASK_PNR = "[REDACTED_PERSONNR]"
MASK_NAME = "[REDACTED_NAME]"


def luhn_valid(digits: str) -> bool:
    """Luhn checksum on a string of decimal digits."""
    if not digits.isdigit() or len(digits) < 2:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:  # every second digit from the right
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def personnummer_candidate_ok(text: str) -> bool:
    """True if a personnummer candidate passes Luhn on its 10 significant digits."""
    digits = re.sub(r"\D", "", text)
    if len(digits) == 12:
        digits = digits[2:]  # drop century
    if len(digits) != 10:
        return False
    return luhn_valid(digits)


@dataclass(frozen=True)
class RedactionResult:
    text: str
    found: list[dict]


def redact(text: str) -> RedactionResult:
    """Mask every PII match in `text`. Returns redacted text + a list of what was found."""
    candidates: list[tuple[int, int, str, str]] = []  # start, end, kind, mask
    for kind, pattern, mask, group in (
        ("email", _EMAIL, MASK_EMAIL, 0),
        ("personnummer", _PNR, MASK_PNR, 0),
        ("phone", _PHONE, MASK_PHONE, 0),
        ("name", _NAME, MASK_NAME, 1),
    ):
        for m in pattern.finditer(text):
            candidates.append((m.start(group), m.end(group), kind, mask))

    # Overlaps (e.g. 0701234567 fits both phone and personnummer): keep the earliest, longest
    # match, so masks never get spliced into each other.
    candidates.sort(key=lambda c: (c[0], -(c[1] - c[0])))
    kept: list[tuple[int, int, str, str]] = []
    for c in candidates:
        if not kept or c[0] >= kept[-1][1]:
            kept.append(c)

    found = [{"kind": k, "original": text[s:e], "start": s, "end": e} for s, e, k, _ in kept]
    result = text
    for start, end, _, mask in reversed(kept):  # right to left so positions stay stable
        result = result[:start] + mask + result[end:]
    return RedactionResult(text=result, found=found)


def redact_conversation(turns: list[dict]) -> list[dict]:
    """Redact `user` and `assistant` content in every turn. Keeps turn structure intact."""
    redacted: list[dict] = []
    for turn in turns:
        t = dict(turn)
        if "content" in t and isinstance(t["content"], str):
            r = redact(t["content"])
            t["content"] = r.text
            t["pii_found"] = r.found
        redacted.append(t)
    return redacted
