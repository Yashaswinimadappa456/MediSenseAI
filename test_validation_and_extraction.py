"""Unit tests for file validation, magic-byte checks, Pillow image checks, and PyMuPDF extraction."""

from __future__ import annotations

import pytest

from app.utils.file_validation import (
    FileValidationError,
    detect_mime_from_bytes,
    validate_uploaded_document,
)
from tests.conftest import (
    make_blank_pdf_bytes,
    make_jpeg_bytes,
    make_png_bytes,
    make_text_pdf_bytes,
)


def test_detect_mime_from_bytes():
    assert detect_mime_from_bytes(b"%PDF-1.7 test") == "application/pdf"
    assert detect_mime_from_bytes(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert detect_mime_from_bytes(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert detect_mime_from_bytes(b"GIF89a") is None
    assert detect_mime_from_bytes(b"") is None


def test_valid_text_pdf_extracts_pdf_text_method():
    sample_text = (
        "Complete Blood Count Laboratory Panel. Hemoglobin: 13.8 g/dL. "
        "White Blood Cell Count: 6.4 K/uL. Platelets: 245 K/uL."
    )
    pdf_bytes = make_text_pdf_bytes(sample_text)
    doc = validate_uploaded_document(pdf_bytes, "application/pdf", 10 * 1024 * 1024)
    assert doc.mime_type == "application/pdf"
    assert doc.extraction_method == "pdf-text"
    assert "Hemoglobin" in doc.extracted_text
    assert doc.page_count == 1


def test_blank_pdf_uses_multimodal_pdf_fallback():
    pdf_bytes = make_blank_pdf_bytes()
    doc = validate_uploaded_document(pdf_bytes, "application/pdf", 10 * 1024 * 1024)
    assert doc.mime_type == "application/pdf"
    assert doc.extraction_method == "multimodal-pdf"
    assert doc.extracted_text == ""


def test_valid_png_and_jpeg_images():
    png_doc = validate_uploaded_document(make_png_bytes(), "image/png", 10 * 1024 * 1024)
    assert png_doc.mime_type == "image/png"
    assert png_doc.extraction_method == "multimodal-image"

    jpg_doc = validate_uploaded_document(make_jpeg_bytes(), "image/jpeg", 10 * 1024 * 1024)
    assert jpg_doc.mime_type == "image/jpeg"
    assert jpg_doc.extraction_method == "multimodal-image"


def test_rejects_empty_and_unsupported_files():
    with pytest.raises(FileValidationError, match="non-empty"):
        validate_uploaded_document(b"", "application/pdf", 10 * 1024 * 1024)

    with pytest.raises(FileValidationError, match="Unsupported file format"):
        validate_uploaded_document(b"hello world", "text/plain", 10 * 1024 * 1024)


def test_rejects_spoofed_extension_or_bad_magic_bytes():
    with pytest.raises(FileValidationError, match="does not appear to be a valid"):
        validate_uploaded_document(b"not really a pdf file", "application/pdf", 10 * 1024 * 1024)

    png_bytes = make_png_bytes()
    with pytest.raises(FileValidationError, match="does not match its declared format"):
        validate_uploaded_document(png_bytes, "image/jpeg", 10 * 1024 * 1024)


def test_rejects_corrupted_pdf_and_corrupted_image():
    with pytest.raises(FileValidationError, match="corrupted or unreadable"):
        validate_uploaded_document(b"%PDF-1.7\nnot valid structure", "application/pdf", 10 * 1024 * 1024)

    with pytest.raises(FileValidationError, match="invalid or corrupted"):
        validate_uploaded_document(b"\x89PNG\r\n\x1a\ncorrupted", "image/png", 10 * 1024 * 1024)


def test_rejects_oversized_file():
    small_limit = 100
    with pytest.raises(FileValidationError, match="exceeds"):
        validate_uploaded_document(make_png_bytes(), "image/png", small_limit)
