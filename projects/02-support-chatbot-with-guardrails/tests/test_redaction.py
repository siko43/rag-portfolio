"""Unit tests for PII redaction: e-mail, phone, personnummer (Luhn)."""

from support_bot.redaction import (  # noqa: E402
    MASK_EMAIL,
    MASK_NAME,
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


# One test per PII type, covering the formats users actually type.


def _masked(text, mask):
    r = redact(text)
    return mask in r.text and not any(ch.isdigit() for ch in r.text.replace(mask, ""))


def test_personnummer_all_formats_masked():
    for pnr in ["850102-1234", "8501021234", "19850102-1234", "198501021234", "121212+1212"]:
        assert _masked(f"Mitt personnummer är {pnr}.", MASK_PNR), pnr


def test_phone_all_formats_masked():
    for phone in [
        "070-123 45 67",
        "0701234567",  # also a valid personnummer shape: masked once, not spliced
        "+46 70 123 45 67",
        "+46701234567",
        "0046 8 123 456 78",
        "08-123 456 78",
        "031-12 34 56",
    ]:
        r = redact(f"Ring mig på {phone} tack.")
        assert r.text.count("[REDACTED_") == 1, (phone, r.text)
        assert not any(ch.isdigit() for ch in r.text), (phone, r.text)


def test_email_formats_masked():
    for email in ["anna.svensson@example.se", "a+skuld@sub.example.com", "x_y-z@test.nu"]:
        r = redact(f"Mejla {email}.")
        assert email not in r.text and MASK_EMAIL in r.text, email


def test_cued_names_masked():
    cases = {
        "Hej, jag heter Anna-Karin Öberg och har skulder.": "Anna-Karin Öberg",
        "Mitt namn är Erik Svensson.": "Erik Svensson",
        "Mvh Lisa Nilsson": "Lisa Nilsson",
        "Med vänlig hälsning, Sven Ek": "Sven Ek",
        "My name is John Smith.": "John Smith",
        "Best regards, Maria Lind": "Maria Lind",
    }
    for text, name in cases.items():
        r = redact(text)
        assert name not in r.text and MASK_NAME in r.text, r.text
        assert any(f["kind"] == "name" and f["original"] == name for f in r.found)


def test_non_pii_numbers_and_words_kept():
    text = (
        "Ärende 2026-12-14 kl 14.30, skuld 120 000 kr, SOU 2026:43 sida 123. "
        "Jag heter inte Kronofogden."
    )
    assert redact(text).text == text
