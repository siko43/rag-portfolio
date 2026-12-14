import io

from pypdf import PdfWriter

from doc_qa.pdf import clean_text, read_pdf_pages


def test_joins_words_split_by_line_break_hyphen():
    assert clean_text("offentliga förvalt-\nningen") == "offentliga förvaltningen"


def test_keeps_real_hyphens():
    assert clean_text("EU-\nkommissionen") == "EU- kommissionen"
    assert clean_text("barn- och ungdomsvård") == "barn- och ungdomsvård"


def test_collapses_whitespace():
    assert clean_text("  a \n\n b\tc  ") == "a b c"


def test_blank_pdf_pages_are_dropped():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)
    assert read_pdf_pages(buf) == []
