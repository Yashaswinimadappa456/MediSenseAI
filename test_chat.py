"""Route tests for /api/reports/chat and /api/chat."""

from __future__ import annotations

from app.services.gemini_service import GeminiServiceError


def test_chat_validates_empty_and_oversized_questions(client):
    empty = client.post("/api/reports/chat", json={"question": "   "})
    assert empty.status_code == 400
    assert "error" in empty.json()

    too_long = client.post("/api/reports/chat", json={"question": "a" * 2001})
    assert too_long.status_code == 400
    assert "error" in too_long.json()


def test_chat_returns_grounded_reply_and_configured_model(client, fake_gemini):
    response = client.post(
        "/api/chat",
        json={
            "question": "What is my hemoglobin level?",
            "reportContext": {"reportTitle": "CBC", "values": [{"name": "Hemoglobin", "value": "13.8", "unit": "g/dL"}]},
            "history": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
            "language": "en",
            "modelMode": "fast",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "fast"
    assert body["modelUsed"] == "gemini-3.5-flash-lite"
    assert "13.8 g/dL" in body["reply"]
    assert fake_gemini.last_call["history_count"] == 2


def test_chat_kannada_mode_and_unknown_mode_fallback(client):
    response = client.post(
        "/api/reports/chat",
        json={
            "question": "ಹಿಮೋಗ್ಲೋಬಿನ್ ಎಂದರೇನು?",
            "language": "kn",
            "modelMode": "nonexistent",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "general"
    assert body["modelUsed"] == "gemini-helium"
    assert "ಹಿಮೋಗ್ಲೋಬಿನ್" in body["reply"]


def test_chat_propagates_paid_tier_error(client, fake_gemini):
    fake_gemini.error_to_raise = GeminiServiceError(
        403,
        "The gemini-4-carbon mode may require a billing-enabled Gemini API key.",
    )
    response = client.post(
        "/api/reports/chat",
        json={"question": "Explain interactions deeply", "modelMode": "deep"},
    )
    assert response.status_code == 403
    assert "billing-enabled" in response.json()["error"]
