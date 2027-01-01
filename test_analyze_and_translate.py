"""Route tests for /api/reports/analyze, /api/analyze, /api/reports/translate, and error mapping."""

from __future__ import annotations

from app.core.config import Settings
from app.services.gemini_service import GeminiServiceError, map_gemini_error
from tests.conftest import make_png_bytes, make_text_pdf_bytes, sample_analysis


def test_analyze_pdf_english_returns_expected_structure(client, fake_gemini):
    pdf_bytes = make_text_pdf_bytes(
        "Complete Blood Count Report. Hemoglobin 13.8 g/dL. WBC 6.5 K/uL. Platelets 250 K/uL."
    )
    response = client.post(
        "/api/reports/analyze",
        files={"file": ("cbc.pdf", pdf_bytes, "application/pdf")},
        data={"language": "en", "readingLevel": "everyday"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "en"
    assert body["extractionMethod"] == "pdf-text"
    assert "Hemoglobin" in body["rawTextExcerpt"]
    assert body["analysis"]["reportTitle"] == "Complete Blood Count Summary"
    assert body["analysis"]["values"][0]["referenceRange"] == ""
    assert fake_gemini.last_call["extraction_method"] == "pdf-text"


def test_analyze_alias_and_kannada_image_upload(client, fake_gemini):
    response = client.post(
        "/api/analyze",
        files={"file": ("lab.png", make_png_bytes(), "image/png")},
        data={"language": "kn", "readingLevel": "detailed"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "kn"
    assert body["extractionMethod"] == "multimodal-image"
    assert "ರಕ್ತ" in body["analysis"]["reportTitle"]
    assert fake_gemini.last_call["language"] == "kn"
    assert fake_gemini.last_call["reading_level"] == "detailed"


def test_analyze_missing_or_invalid_file_returns_400(client):
    missing = client.post("/api/reports/analyze", data={"language": "en"})
    assert missing.status_code == 400
    assert "error" in missing.json()

    spoofed = client.post(
        "/api/reports/analyze",
        files={"file": ("fake.pdf", b"plain text", "application/pdf")},
    )
    assert spoofed.status_code == 400
    assert "error" in spoofed.json()


def test_analyze_handles_gemini_service_error(client, fake_gemini):
    fake_gemini.error_to_raise = GeminiServiceError(429, "Rate limited.")
    response = client.post(
        "/api/reports/analyze",
        files={"file": ("lab.png", make_png_bytes(), "image/png")},
    )
    assert response.status_code == 429
    assert response.json() == {"error": "Rate limited."}


def test_translate_english_to_kannada(client):
    payload = {
        "analysis": sample_analysis("en").model_dump(exclude_none=True),
        "targetLanguage": "kn",
    }
    response = client.post("/api/reports/translate", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "kn"
    assert body["analysis"]["values"][0]["value"] == "13.8"
    assert body["analysis"]["values"][0]["unit"] == "g/dL"


def test_translate_alias_rejects_missing_analysis(client):
    response = client.post("/api/translate", json={"targetLanguage": "kn"})
    assert response.status_code == 400
    assert "error" in response.json()


def test_map_gemini_error_modes():
    missing_key = map_gemini_error(RuntimeError("boom"), api_key_present=False)
    assert missing_key.status_code == 503

    class Fake403(Exception):
        status_code = 403

    paid_hint = map_gemini_error(
        Fake403("PERMISSION_DENIED"),
        api_key_present=True,
        model_name="gemini-4-neon",
        mode_key="complex",
    )
    assert paid_hint.status_code == 403
    assert "billing-enabled" in paid_hint.message

    cfg = Settings()
    assert cfg.chat_model_map["general"]["model"] == "gemini-helium"
    assert cfg.chat_model_map["fast"]["model"] == "gemini-3.5-flash-lite"
    assert cfg.chat_model_map["complex"]["model"] == "gemini-4-neon"
    assert cfg.chat_model_map["deep"]["model"] == "gemini-4-carbon"
