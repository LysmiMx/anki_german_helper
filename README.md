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

---

## Recipient Setup Guide (Windows)

This section is for the **card recipient** — the friend who receives Anki cards.
No Python knowledge or installation is needed.

### Prerequisites

1. **Anki Desktop** — [download from apps.ankiweb.net](https://apps.ankiweb.net/)
2. **AnkiConnect add-on** — install inside Anki:
   - Tools → Add-ons → Get Add-ons → code **2055492159** → OK → restart Anki

### Installation

1. Receive the `GermanAnkiHelperBridge.zip` from the card sender.
2. Extract it anywhere (e.g. `C:\Users\YourName\AnkiBridge\`).
3. Double-click **GermanAnkiHelperBridge.exe** — no installer needed.

### First-Run Setup Wizard

The wizard opens automatically on first launch and asks for:

| Field | Where to find it | Example |
|---|---|---|
| **Backend URL** | Provided by the card sender | `https://anki.example.com` |
| **Bridge Token** | Provided by the card sender | `tok_abc123…` |
| **Target Deck** | Deck name in your Anki | `Deutsch::Aktiver_Wortschatz` |
| **Poll Interval** | How often to check (seconds) | `30` |

Click **Save & Test** — the wizard runs all five connection tests automatically.

### Connection Tests

Open the **Connection Tests** tab at any time to check:

| Test | What it verifies |
|---|---|
| Backend connection | Backend server is reachable |
| Bridge token | Token is valid and accepted |
| AnkiConnect | Anki Desktop is running with AnkiConnect installed |
| Target deck | Your deck exists in Anki |
| Note type | `GermanAnkiHelperBasic` note type exists (auto-created if missing) |

A green ✓ means everything is working. Red ✗ shows an actionable error message.

### Daily Use

1. Make sure **Anki Desktop is open**.
2. Double-click `GermanAnkiHelperBridge.exe` (or enable autostart — see below).
3. Click **▶ Start Bridge** in the Status tab.
4. Cards sent to you will appear in your Anki deck automatically.

The Bridge only makes **outbound** HTTP requests to the backend server.
It does **not** expose AnkiConnect or any local port to the internet.

### Autostart (optional)

In the **Settings** tab, tick:  
☑ *Start Bridge automatically at Windows login*

This adds the exe to your Windows registry run key (`HKCU\...\Run`) —
no admin rights needed, and it can be removed any time by unticking the same box.

### Troubleshooting

| Symptom | Fix |
|---|---|
| "Anki not running" or "AnkiConnect unavailable" | Open Anki Desktop before starting the Bridge |
| "AnkiConnect add-on missing" | Install add-on code 2055492159 in Anki → restart Anki |
| "Token rejected" | Ask the card sender for a new token |
| "Backend unavailable" | Check your internet connection; ask sender to verify the server is up |
| "Deck not found" | The Bridge creates missing decks automatically — just start it |
| Cards not arriving | Check the **Log** tab for errors; ensure you clicked ▶ Start Bridge |

Log file location: `%APPDATA%\GermanAnkiHelperBridge\bridge.log`  
Config file location: `%APPDATA%\GermanAnkiHelperBridge\config.json`

---

## Building the Bridge Executable (developer)

Run from the project root (requires Python 3.11+):

```bat
build_bridge.bat
```

Output: `dist\GermanAnkiHelperBridge\GermanAnkiHelperBridge.exe`

Zip the `dist\GermanAnkiHelperBridge\` folder and send it to the recipient.

Manual build command:

```bash
pip install pyinstaller pystray pillow
python -m PyInstaller bridge_dist.spec --noconfirm
```
