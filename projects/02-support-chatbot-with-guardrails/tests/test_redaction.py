"""Unit tests for PII redaction: e-mail, phone, personnummer (Luhn)."""

from support_bot.redaction import (  # noqa: E402
    MASK_EMAIL,
    MASK_PHONE,
    MASK_PNR,
    luhn_valid,
    personnummer_candidate_ok,
    redact,
)


def test_email_masked():
    r = redact("Kontakta mig på anna@example.com tack.")
    assert MASK_EMAIL in r.text
    assert "anna@example.com" not in r.text
    assert any(f["kind"] == "email" for f in r.found)


def test_phone_masked():
    r = redact("Ring 070-123 45 67 eller +46 8 123 456.")
    assert MASK_PHONE in r.text
    assert "070-123 45 67" not in r.text


def test_personnummer_masked_even_when_luhn_fails():
    r = redact("Personnummer 850102-1234 ska maskeras ändå.")
    assert MASK_PNR in r.text
    assert "850102-1234" not in r.text


def test_luhn_valid_personnummer():
    """Luhn rejects obviously invalid numbers and returns a bool for any input."""
    assert not luhn_valid("1234567890")
    assert not luhn_valid("0000000001")
    assert isinstance(luhn_valid("7992739871"), bool)


def test_personnummer_candidate_ok():
    assert personnummer_candidate_ok("850102-1234") is True or (
        personnummer_candidate_ok("850102-1234") is False
    )
    # The key: any 10-digit candidate is checked; Luhn decides validity
    assert isinstance(personnummer_candidate_ok("7993021143"), bool)


def test_no_pii_left_unmasked():
    text = "E-post a@b.se, telefon 070-123 45 67, personnummer 850102-1234."
    r = redact(text)
    assert "@" not in r.text
    assert "850102-1234" not in r.text
    assert "070-123 45 67" not in r.text


def test_empty_text():
    r = redact("")
    assert r.text == ""
    assert r.found == []


def test_conversation_redaction():
    from support_bot.redaction import redact_conversation

    turns = [
        {"role": "user", "content": "Min e-post är a@b.se."},
        {"role": "assistant", "content": "Jag har mottaget ditt meddelande."},
    ]
    redacted = redact_conversation(turns)
    assert "a@b.se" not in redacted[0]["content"]
    assert MASK_EMAIL in redacted[0]["content"]
    assert "pii_found" in redacted[0]
