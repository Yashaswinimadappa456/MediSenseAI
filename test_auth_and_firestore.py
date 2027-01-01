"""Authentication, owner-isolation, report CRUD, and settings route tests."""

from __future__ import annotations

from app.models.schemas import ReportRecord
from app.services.firebase_service import FirebaseServiceError
from tests.conftest import sample_analysis


def _make_report(report_id: str, owner_id: str) -> ReportRecord:
    return ReportRecord(
        id=report_id,
        ownerId=owner_id,
        fileName="cbc_report.pdf",
        fileSizeBytes=2048,
        mimeType="application/pdf",
        extractionMethod="pdf-text",
        rawTextExcerpt="Hemoglobin 13.8 g/dL",
        activeLanguage="en",
        isDemo=False,
        translations={"en": sample_analysis("en")},
        uploadedAt="2027-01-01T08:00:00+00:00",
    )


def test_protected_routes_require_auth(client):
    assert client.get("/api/reports").status_code == 401
    assert client.get("/api/reports/report-1").status_code == 401
    assert client.delete("/api/reports/report-1").status_code == 401
    assert client.get("/api/settings").status_code == 401
    assert client.put("/api/settings", json={"defaultLanguage": "kn"}).status_code == 401


def test_owner_isolation_and_report_delete_cascade(auth_client_factory, fake_firebase):
    fake_firebase.reports["user_a"] = {"rep_a1": _make_report("rep_a1", "user_a")}
    fake_firebase.reports["user_b"] = {"rep_b1": _make_report("rep_b1", "user_b")}
    fake_firebase.message_counts["user_a:rep_a1"] = 4

    client_a = auth_client_factory("user_a", email="a@example.com")
    # User A sees only their own report
    list_res = client_a.get("/api/reports")
    assert list_res.status_code == 200
    assert [r["id"] for r in list_res.json()["reports"]] == ["rep_a1"]

    # User A cannot read or delete User B's report
    assert client_a.get("/api/reports/rep_b1").status_code == 404
    assert client_a.delete("/api/reports/rep_b1").status_code == 404

    # Invalid ID format rejected with 400
    assert client_a.get("/api/reports/bad$id!").status_code == 400

    # User A deletes own report and associated messages cascade
    del_res = client_a.delete("/api/reports/rep_a1")
    assert del_res.status_code == 200
    assert del_res.json() == {"ok": True, "deletedId": "rep_a1", "deletedMessagesCount": 4}
    assert client_a.get("/api/reports/rep_a1").status_code == 404


def test_settings_get_and_put(auth_client_factory):
    client_u = auth_client_factory("user_s", email="s@example.com", display_name="Priya")

    initial = client_u.get("/api/settings")
    assert initial.status_code == 200
    assert initial.json()["defaultLanguage"] == "en"
    assert initial.json()["autoSaveReports"] is True

    updated = client_u.put(
        "/api/settings",
        json={
            "defaultLanguage": "kn",
            "simplifyReadingLevel": "detailed",
            "autoSaveReports": False,
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["defaultLanguage"] == "kn"
    assert body["simplifyReadingLevel"] == "detailed"
    assert body["autoSaveReports"] is False


def test_firestore_error_returns_clean_500(auth_client_factory, fake_firebase):
    fake_firebase.error_to_raise = FirebaseServiceError(500, "Could not load your saved reports right now.")
    client_u = auth_client_factory("user_err")
    res = client_u.get("/api/reports")
    assert res.status_code == 500
    assert res.json() == {"error": "Could not load your saved reports right now."}
