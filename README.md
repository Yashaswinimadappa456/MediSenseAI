# MediSense AI — Python FastAPI Backend

This directory contains the standalone **Python 3.12+ / FastAPI** backend migrated from the Node.js/Express `server.ts`. It handles all Gemini API calls (`google-genai` Interactions API), in-memory PDF/image validation and text extraction (`PyMuPDF` + `Pillow`), Firebase ID token verification, and owner-scoped Cloud Firestore operations (`firebase-admin`).

> **Runtime Note:** Google AI Studio Build runs on a Node.js runtime, so the root `server.ts` remains intact for live AI Studio preview. Run this FastAPI backend in a Python 3.12+ environment (such as VS Code, Google Antigravity, or a container/Cloud Run Python service).

## Directory Structure

```text
backend/
├── app/
│   ├── core/
│   │   ├── config.py        # Env-driven Settings & configurable Gemini model map
│   │   ├── logging.py       # Structured JSON logging (sensitive fields redacted)
│   │   └── security.py      # Firebase ID token verification & ID format checks
│   ├── models/
│   │   └── schemas.py       # Pydantic v2 models matching frontend & Firestore blueprint
│   ├── routes/
│   │   ├── health.py        # GET /api/health
│   │   ├── reports.py       # Analyze, translate, chat, list, get, delete (+ aliases)
│   │   └── settings.py      # GET/PUT /api/settings
│   ├── services/
│   │   ├── firebase_service.py  # Lazy Firebase Admin SDK + named Firestore DB CRUD
│   │   └── gemini_service.py    # google-genai Interactions API wrapper
│   ├── utils/
│   │   └── file_validation.py   # Magic bytes, 10 MB limit, Pillow & PyMuPDF checks
│   └── main.py              # FastAPI app, CORS, security headers, error handlers
├── tests/                   # Pytest unit & route test suite
├── .env.example
├── .gitignore
├── pytest.ini
└── requirements.txt
```

## Quick Start (Python 3.12+)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your GEMINI_API_KEY and Firebase Admin credentials
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive OpenAPI docs will be available locally at `http://localhost:8000/docs`.

## Running Automated Tests

```bash
cd backend
pytest
```

All tests in `tests/` use in-memory PDF/PNG/JPEG fixtures and isolated unit-test stubs for Gemini and Firestore so no external network calls or secrets are required.

## API Endpoints

| Method | Path | Compatibility Alias | Auth | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | — | Public | Service liveness check (`{"ok": true}`) |
| `POST` | `/api/reports/analyze` | `POST /api/analyze` | Optional* | Validate PDF/JPG/PNG in memory and return structured EN/KN analysis |
| `POST` | `/api/reports/translate` | `POST /api/translate` | Optional* | Translate structured analysis between EN and KN keeping values verbatim |
| `POST` | `/api/reports/chat` | `POST /api/chat` | Optional* | Grounded multi-turn Q&A with configurable Gemini model mode |
| `GET` | `/api/reports` | — | Required | List authenticated user's saved reports (owner-scoped, bounded limit) |
| `GET` | `/api/reports/{report_id}` | — | Required | Fetch a single saved report owned by the authenticated user |
| `DELETE` | `/api/reports/{report_id}` | — | Required | Delete a report and cascade-delete associated chat messages |
| `GET` | `/api/settings` | — | Required | Fetch authenticated user's profile and reading preferences |
| `PUT` | `/api/settings` | — | Required | Update authenticated user's language, reading level, or auto-save preference |

\* Controlled by `ALLOW_GUEST_AI` (defaults to `true`). If an `Authorization: Bearer <id_token>` header is supplied, it is always verified via Firebase Admin SDK.

## Security Safeguards

- Secrets (`GEMINI_API_KEY`, service-account JSON) stay strictly server-side; never expose them in frontend bundles or commit `.env` files.
- Uploaded files are processed strictly in memory and never written permanently to disk.
- Uploads enforce a 10 MB cap (streaming chunk read), MIME allowlist, magic-byte inspection, Pillow image integrity verification, and PyMuPDF encrypted/corrupt/empty PDF checks.
- Structured JSON logging records only metadata (`request_id`, method, path, status, duration, error class name) and redacts report contents, questions, prompts, tokens, and emails.
- CORS restricts origins via `ALLOWED_ORIGINS` (wildcards are stripped).
- Protected Firestore routes require a verified non-revoked Firebase ID token and strictly scope reads/deletes to `/users/{uid}/...`.
