import pytest
from fastapi import HTTPException
from backend.app.extraction import parse, pdf, SIZE, LIMIT


def make_pdf(text="", password=False):
    with pdf.open() as doc:
        page = doc.new_page()
        if text:
            page.insert_text((50, 60), text)
        return (
            doc.tobytes(encryption=pdf.PDF_ENCRYPT_AES_256, user_pw="fiction")
            if password
            else doc.tobytes()
        )


def test_parse():
    assert parse("ok.txt", "", "😀é\r\nété".encode()) == "😀é\nété"
    assert parse("ok.pdf", "application/pdf", make_pdf("Mardi")).strip() == "Mardi"


@pytest.mark.parametrize(
    "name,data,code",
    [
        ("x.pdf", b"%PDF-123", "invalid"),
        ("x.pdf", make_pdf(), "ocr"),
        ("x.pdf", make_pdf("Secret", True), "encrypted"),
        ("x.txt", b"", "empty"),
        ("x.txt", b"\xff", "invalid"),
        ("x.txt", b"a" * (LIMIT + 1), "limit"),
        ("x.pdf", bytes(SIZE + 1), "limit"),
    ],
    ids=["corrupt", "blank", "encrypted", "empty", "binary", "chars", "bytes"],
)
def test_bad(name, data, code):
    with pytest.raises(HTTPException) as result:
        parse(name, "", data)
    assert result.value.detail == code
