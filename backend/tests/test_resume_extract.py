"""Uploaded resumes become the plain text stored for tailoring."""

import io

import pytest
from docx import Document

pytestmark = pytest.mark.asyncio


def _docx_bytes(text: str) -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pdf_bytes(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET\n".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


async def test_extract_markdown(client):
    resp = await client.post(
        "/resumes/extract",
        files={"file": ("Master.md", b"# Zach\n\nSoftware engineer\n", "text/markdown")},
    )
    assert resp.status_code == 200
    assert "Software engineer" in resp.json()["text"]


async def test_extract_docx(client):
    resp = await client.post(
        "/resumes/extract",
        files={
            "file": (
                "resume.docx",
                _docx_bytes("Built dashboards"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200
    assert resp.json()["text"] == "Built dashboards"


async def test_extract_pdf(client):
    resp = await client.post(
        "/resumes/extract",
        files={"file": ("resume.pdf", _pdf_bytes("Hello Resume"), "application/pdf")},
    )
    assert resp.status_code == 200
    assert "Hello Resume" in resp.json()["text"]


async def test_extract_rejects_unknown_type(client):
    resp = await client.post(
        "/resumes/extract",
        files={"file": ("notes.rtf", b"hello", "application/rtf")},
    )
    assert resp.status_code == 400
    assert "PDF" in resp.json()["detail"]


async def test_extract_rejects_empty_markdown(client):
    resp = await client.post(
        "/resumes/extract",
        files={"file": ("empty.md", b"   \n", "text/markdown")},
    )
    assert resp.status_code == 400
    assert "No text" in resp.json()["detail"]
