"""Deterministic PII redaction: e-mail, phone numbers, Swedish personnummer (Luhn).

No LLM is involved. Patterns are conservative: we mask anything that looks like PII even if
Luhn fails, because an invalid-looking number can still be a real identifier that should not
leave the user's device. Luhn is only used for *classification*, not as the sole protection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(
    r"(?<!\d)(\+?46[\s\-]?)?(\(?0\d{1,3}\)?[\s\-]?\d{3,})([\s\-]?\d{2,}){1,3}(?!\d)"
)
# Swedish personnummer: YYMMDD-XXXX, YYYYMMDDXXXX, YYMMDDXXXX, YYYYMMDD-XXXX
_PNR = re.compile(r"(?<!\d)(19|20)?\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])[\- ]?\d{4}(?!\d)")

MASK_EMAIL = "[REDACTED_EMAIL]"
MASK_PHONE = "[REDACTED_PHONE]"
MASK_PNR = "[REDACTED_PERSONNR]"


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
    found: list[dict] = []
    result = text

    # Mask from right to left so positions stay stable.
    matches: list[tuple[int, int, str, str]] = []
    for m in _EMAIL.finditer(text):
        found.append({"kind": "email", "original": m.group(0), "start": m.start(), "end": m.end()})
        matches.append((m.start(), m.end(), MASK_EMAIL))
    for m in _PHONE.finditer(text):
        found.append({"kind": "phone", "original": m.group(0), "start": m.start(), "end": m.end()})
        matches.append((m.start(), m.end(), MASK_PHONE))
    for m in _PNR.finditer(text):
        found.append(
            {"kind": "personnummer", "original": m.group(0), "start": m.start(), "end": m.end()}
        )
        matches.append((m.start(), m.end(), MASK_PNR))

    matches.sort(key=lambda x: x[0], reverse=True)
    for start, end, mask in matches:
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
