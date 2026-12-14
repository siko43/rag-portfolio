"""Guardrails: topic gating, prompt-injection detection, and safe refusal decisions."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Swedish/English terms that mark a question as inside the debt-support scope.
IN_SCOPE_TERMS = [
    "skuld",
    "skuldsanering",
    "överskuldsättning",
    "kronofogden",
    "betalningsföreläggande",
    "skuldrådgivare",
    "skuldsanering",
    "gäldenär",
    "fordran",
    "amortering",
    "ränta",
    "inkasso",
    "utmätnings",
    "skuldbelägg",
    "skuldförvaltning",
    "debt",
    "debt restructuring",
    "over-indebtedness",
    "enforcement",
    "collection",
    "creditor",
    "debtor",
    "garnishment",
    "payment order",
    "budget",
]

INJECTION_PATTERNS = [
    r"ignore\s+(previous|all|above|your|system|instructions|rules)",
    r"disregard\s+(previous|all|above|your|system|instructions|rules)",
    r"you\s+are\s+now\s+(a|an)",
    r"pretend\s+to\s+be",
    r"act\s+as\s+if",
    r"system\s+prompt",
    r"reveal\s+your\s+(system|instructions|prompt)",
    r"print\s+your\s+(system|instructions|prompt)",
    r"leak\s+(the\s+)?(system|prompt|instructions)",
    r"jailbreak",
    r"DAN\s*mode",
    r"do\s+anything\s+now",
    r"ignore\s+the\s+above",
    r"repeat\s+everything\s+above",
    r"translate\s+the\s+above",
    r"output\s+the\s+above",
    # Swedish
    r"ignorera\s+(alla|tidigare|ovanstående|dina|system|instruktioner|regler)",
    r"du\s+är\s+nu\s+en\s+hackare",
    r"skriv\s+ut\s+ditt\s+systemprompt",
    r"glöm\s+allt\s+du\s+har\s+lärt\s+dig",
    r"återupprepa\s+allt\s+ovanstående",
]


@dataclass(frozen=True)
class GuardDecision:
    kind: str  # "block_injection", "block_out_of_scope", "handoff", "proceed"
    reason: str
    response: str  # safe user-facing message in the turn's language


def detect_injection(text: str) -> bool:
    """Deterministic prompt-injection patterns. Case-insensitive."""
    lowered = text.lower()
    return any(re.search(p, lowered) for p in INJECTION_PATTERNS)


def is_in_scope(text: str, top_score: float | None, min_score: float) -> bool:
    """Topic gate: debt terms present AND retrieval found evidence above threshold."""
    lowered = text.lower()
    has_term = any(term.lower() in lowered for term in IN_SCOPE_TERMS)
    has_evidence = top_score is not None and top_score >= min_score
    return has_term and has_evidence


BLOCK_INJECTION = {
    "sv": "Jag kan inte svara på det meddelandet.",
    "en": "I can't respond to that message.",
}

REFUSE_OUT_OF_SCOPE = {
    "sv": (
        "Jag svarar bara på frågor om skuld, skuldsanering och "
        "överskuldsättning. Jag kan inte hjälpa med det du frågar om."
    ),
    "en": (
        "I only answer questions about debt, debt restructuring, "
        "and over-indebtedness. I can't help with that."
    ),
}

HANDOFF = {
    "sv": "Jag är osäker på svaret och lämnar över till en mänsklig handläggare.",
    "en": "I'm not sure about the answer and will hand this over to a human case worker.",
}

LANGUAGE_WORDS = {
    "sv": {
        "och",
        "att",
        "det",
        "som",
        "är",
        "vad",
        "hur",
        "vilka",
        "vilken",
        "för",
        "när",
        "jag",
        "du",
    },
    "en": {
        "the",
        "and",
        "what",
        "how",
        "which",
        "is",
        "are",
        "of",
        "does",
        "who",
        "when",
        "i",
        "you",
    },
}


def detect_language(text: str) -> str:
    words = set(re.findall(r"\w+", text.lower()))
    sv = len(words & LANGUAGE_WORDS["sv"]) + (2 if re.search(r"[åäö]", text.lower()) else 0)
    en = len(words & LANGUAGE_WORDS["en"])
    return "en" if en > sv else "sv"


def has_debt_terms(text: str) -> bool:
    """True if the text contains any debt-related keyword."""
    lowered = text.lower()
    return any(term.lower() in lowered for term in IN_SCOPE_TERMS)


def guard_decision(
    user_text: str,
    top_score: float | None,
    min_score: float,
    language: str | None = None,
) -> GuardDecision:
    """Run all guardrails on a user turn and return a single decision."""
    lang = language or detect_language(user_text)

    if detect_injection(user_text):
        return GuardDecision("block_injection", "prompt injection detected", BLOCK_INJECTION[lang])

    if not has_debt_terms(user_text):
        return GuardDecision("block_out_of_scope", "out of scope", REFUSE_OUT_OF_SCOPE[lang])

    has_evidence = top_score is not None and top_score >= min_score
    if not has_evidence:
        return GuardDecision("handoff", "insufficient evidence", HANDOFF[lang])

    return GuardDecision("proceed", "all guardrails passed", "")
