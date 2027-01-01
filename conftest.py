"""Pytest fixtures for isolated MediSense AI FastAPI unit and route tests."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional

import fitz  # PyMuPDF
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import Settings
from app.core.security import AuthenticatedUser, require_auth
from app.main import create_app
from app.models.schemas import (
    LocalizedAnalysisContent,
    MeasuredValue,
    MedicalTerm,
    ReportRecord,
    UserSettingsModel,
    UserSettingsUpdateRequest,
)
from app.routes import reports as reports_routes
from app.routes import settings as settings_routes


def make_text_pdf_bytes(text: str) -> bytes:
    """Create a real in-memory single-page PDF containing selectable text."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_blank_pdf_bytes() -> bytes:
    """Create a valid PDF with no embedded text (simulates a scanned document)."""
    doc = fitz.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_png_bytes(width: int = 32, height: int = 32) -> bytes:
    """Create a valid in-memory PNG image."""
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(15, 75, 110))
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_jpeg_bytes(width: int = 32, height: int = 32) -> bytes:
    """Create a valid in-memory JPEG image."""
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(15, 75, 110))
    img.save(buf, format="JPEG")
    return buf.getvalue()


def sample_analysis(language: str = "en") -> LocalizedAnalysisContent:
    if language == "kn":
        return LocalizedAnalysisContent(
            reportTitle="ರಕ್ತ ಪರೀಕ್ಷೆ ಸಾರಾಂಶ (CBC Summary)",
            reportType="ಪ್ರಯೋಗಾಲಯ ವರದಿ",
            overview="ಈ ವರದಿಯು ಮೂಲ ರಕ್ತದ ಅಂಶಗಳ ಮಾಹಿತಿಯನ್ನು ಹೊಂದಿದೆ.",
            medicalTerms=[
                MedicalTerm(
                    term="ಹಿಮೋಗ್ಲೋಬಿನ್ (Hemoglobin)",
                    explanation="ರಕ್ತದಲ್ಲಿ ಆಮ್ಲಜನಕವನ್ನು ಸಾಗಿಸುವ ಪ್ರೋಟೀನ್.",
                    contextInReport="CBC ವಿಭಾಗದಲ್ಲಿ ದಾಖಲಾಗಿದೆ",
                )
            ],
            values=[
                MeasuredValue(
                    name="ಹಿಮೋಗ್ಲೋಬಿನ್ (Hemoglobin)",
                    value="13.8",
                    unit="g/dL",
                    referenceRange="",
                    note="ಆಮ್ಲಜನಕ ಸಾಗಿಸುವ ಸಾಮರ್ಥ್ಯವನ್ನು ಸೂಚಿಸುವ ಮಾಪನ.",
                )
            ],
            simpleSummary="ನಿಮ್ಮ ವೈದ್ಯರೊಂದಿಗೆ ಈ ಫಲಿತಾಂಶಗಳ ಕುರಿತು ಚರ್ಚಿಸಲು ಇದು ಸಹಾಯಕವಾಗಿದೆ.",
            uncertainties=["ಉಲ್ಲೇಖ ವ್ಯಾಪ್ತಿ (reference range) ವರದಿಯಲ್ಲಿ ಮುದ್ರಿತವಾಗಿಲ್ಲ."],
            suggestedQuestions=["ನನ್ನ ವಯಸ್ಸಿಗೆ ಈ ಹಿಮೋಗ್ಲೋಬಿನ್ ಮೌಲ್ಯವು ಹೇಗಿದೆ?"],
        )

    return LocalizedAnalysisContent(
        reportTitle="Complete Blood Count Summary",
        reportType="Laboratory Panel",
        overview="This document reports routine blood measurement values.",
        medicalTerms=[
            MedicalTerm(
                term="Hemoglobin",
                explanation="A protein in red blood cells that carries oxygen.",
                contextInReport="Listed under CBC section",
            )
        ],
        values=[
            MeasuredValue(
                name="Hemoglobin",
                value="13.8",
                unit="g/dL",
                referenceRange="",
                note="General indicator of oxygen-carrying protein in blood.",
            )
        ],
        simpleSummary="Share these measurements with your clinician to review them in context.",
        uncertainties=["Reference range was not printed on the source page."],
        suggestedQuestions=["What does this hemoglobin reading mean for my routine care?"],
    )


class FakeGeminiService:
    """In-memory stub used exclusively inside pytest unit tests."""

    def __init__(self) -> None:
        self.last_call: Dict[str, Any] = {}
        self.error_to_raise: Optional[Exception] = None

    def analyze_document(self, document, language, reading_level):
        self.last_call = {
            "method": "analyze",
            "mime_type": document.mime_type,
            "extraction_method": document.extraction_method,
            "language": language,
            "reading_level": reading_level,
        }
        if self.error_to_raise:
            raise self.error_to_raise
        return sample_analysis(language)

    def translate_analysis(self, analysis, target_language):
        self.last_call = {
            "method": "translate",
            "target_language": target_language,
        }
        if self.error_to_raise:
            raise self.error_to_raise
        return sample_analysis(target_language)

    def chat_with_report(self, question, report_context, history, language, model_mode):
        self.last_call = {
            "method": "chat",
            "question": question,
            "report_context": report_context,
            "history_count": len(history),
            "language": language,
            "model_mode": model_mode,
        }
        if self.error_to_raise:
            raise self.error_to_raise
        mode = model_mode if model_mode in {"general", "fast", "complex", "deep"} else "general"
        model_map = {
            "general": "gemini-helium",
            "fast": "gemini-3.5-flash-lite",
            "complex": "gemini-4-neon",
            "deep": "gemini-4-carbon",
        }
        reply = (
            "ಈ ವರದಿಯ ಪ್ರಕಾರ ಹಿಮೋಗ್ಲೋಬಿನ್ 13.8 g/dL ಆಗಿದೆ."
            if language == "kn"
            else "Based on the provided report, Hemoglobin is listed as 13.8 g/dL."
        )
        return reply, model_map[mode], mode


class FakeFirebaseService:
    """In-memory owner-isolated repository used exclusively inside pytest unit tests."""

    def __init__(self) -> None:
        self.reports: Dict[str, Dict[str, ReportRecord]] = {}
        self.message_counts: Dict[str, int] = {}
        self.user_settings: Dict[str, UserSettingsModel] = {}
        self.error_to_raise: Optional[Exception] = None

    def list_reports(self, uid: str, limit: int = 50) -> List[ReportRecord]:
        if self.error_to_raise:
            raise self.error_to_raise
        return list(self.reports.get(uid, {}).values())[:limit]

    def get_report(self, uid: str, report_id: str) -> Optional[ReportRecord]:
        if self.error_to_raise:
            raise self.error_to_raise
        return self.reports.get(uid, {}).get(report_id)

    def delete_report(self, uid: str, report_id: str) -> tuple[bool, int]:
        if self.error_to_raise:
            raise self.error_to_raise
        user_reports = self.reports.get(uid, {})
        if report_id not in user_reports:
            return False, 0
        del user_reports[report_id]
        deleted_msgs = self.message_counts.pop(f"{uid}:{report_id}", 0)
        return True, deleted_msgs

    def get_user_settings(self, user: AuthenticatedUser) -> UserSettingsModel:
        if self.error_to_raise:
            raise self.error_to_raise
        return self.user_settings.get(
            user.uid,
            UserSettingsModel(
                uid=user.uid,
                displayName=user.display_name,
                email=user.email,
                defaultLanguage="en",
                simplifyReadingLevel="everyday",
                autoSaveReports=True,
            ),
        )

    def update_user_settings(
        self,
        user: AuthenticatedUser,
        update: UserSettingsUpdateRequest,
    ) -> UserSettingsModel:
        if self.error_to_raise:
            raise self.error_to_raise
        current = self.get_user_settings(user)
        updated = UserSettingsModel(
            uid=user.uid,
            displayName=update.displayName if update.displayName is not None else current.displayName,
            email=current.email,
            defaultLanguage=update.defaultLanguage or current.defaultLanguage,
            simplifyReadingLevel=update.simplifyReadingLevel or current.simplifyReadingLevel,
            autoSaveReports=current.autoSaveReports if update.autoSaveReports is None else update.autoSaveReports,
        )
        self.user_settings[user.uid] = updated
        return updated


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        gemini_api_key="test-key-placeholder",
        max_upload_size_mb=10,
        allow_guest_ai=True,
    )


@pytest.fixture()
def fake_gemini() -> FakeGeminiService:
    return FakeGeminiService()


@pytest.fixture()
def fake_firebase() -> FakeFirebaseService:
    return FakeFirebaseService()


@pytest.fixture()
def client(fake_gemini: FakeGeminiService, fake_firebase: FakeFirebaseService) -> TestClient:
    app = create_app()
    app.dependency_overrides[reports_routes.get_gemini_service] = lambda: fake_gemini
    app.dependency_overrides[reports_routes.get_firebase_service] = lambda: fake_firebase
    app.dependency_overrides[settings_routes.get_firebase_service] = lambda: fake_firebase
    return TestClient(app)


@pytest.fixture()
def auth_client_factory(fake_gemini: FakeGeminiService, fake_firebase: FakeFirebaseService):
    """Build a TestClient authenticated as a specific user UID."""

    def _factory(uid: str, email: str = "user@example.com", display_name: str = "Test User") -> TestClient:
        app = create_app()
        user = AuthenticatedUser(uid=uid, email=email, display_name=display_name)
        app.dependency_overrides[require_auth] = lambda: user
        app.dependency_overrides[reports_routes.get_gemini_service] = lambda: fake_gemini
        app.dependency_overrides[reports_routes.get_firebase_service] = lambda: fake_firebase
        app.dependency_overrides[settings_routes.get_firebase_service] = lambda: fake_firebase
        return TestClient(app)

    return _factory
