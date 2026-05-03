# German Anki Helper

German Anki Helper turns German words from study sessions into grammar-focused Anki cards. The MVP keeps review and delivery separate: generated cards must be approved by the owner, then explicitly sent to selected recipients.

## Architecture

- `backend/` — Python 3.11+ FastAPI service. It owns sessions, input items, generated cards, review state, explicit Send, delivery records, Bridge tokens, settings, and persistence through SQLAlchemy 2.x async models.
- `bridge/` — Python 3.11+ local Bridge skeleton. Later stages will poll the backend, claim pending deliveries, call local AnkiConnect, and report import results.
- `frontend/` — React 18 + TypeScript + Vite + TailwindCSS browser app skeleton.
- `shared/` — Python shared domain package for reusable schemas/enums across backend and Bridge code.

## Stack

- Backend: FastAPI, SQLAlchemy 2.x async, SQLite for development, PostgreSQL-ready configuration for production, Alembic, pytest.
- Bridge: Python, httpx, pytest.
- Frontend: React 18, TypeScript, Vite, TailwindCSS.

## Core rules

- Stable IDs are always computed by the backend after validation; LLM output must not provide them.
- Approve confirms card quality; Send creates per-recipient delivery records.
- Delivery goes through local Bridges and AnkiConnect. The backend never writes directly to AnkiWeb.
- Bridge tokens are recipient-bound; recipients are derived from tokens, not request parameters.

## Development entry points

```bash
uvicorn backend.main:app --reload
python -m bridge.main
cd frontend && npm install && npm run dev
```
