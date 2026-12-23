# Shetkari Awaaz

A **multilingual voice-only web assistant** for checking **real-time market prices of farmer-yielded crops by region** (from villages and local APMCs to districts, states, and countries). Users speak into the microphone, the app searches live web sources via **Tavily**, frames the answer with **Groq** strictly from search results, and automatically plays back the spoken reply — accompanied by a clean price card with verified source links.

---

## Features

- **Voice-Only Interface:** Speak your question (no text chat composer or chat bubbles). Incoming voice replies **auto-play by default** using a shared, user-gesture-unlocked audio player, with a **Play / Pause** button and progress bar on every message.
- **Multilingual UI & Voice:**
  - **UI Language Switcher:** `English`, `हिन्दी (Hindi)`, and `मराठी (Marathi)` (persisted in `localStorage` and synced with the voice selector on Login, Register, and Chat pages).
  - **Voice Languages:** Auto-detect, Marathi (`mr`), Hindi (`hi`), English (`en`), Gujarati (`gu`), Punjabi (`pa`), Bengali (`bn`), Tamil (`ta`), Telugu (`te`), Kannada (`kn`), Malayalam (`ml`), and Urdu (`ur`). Includes Marathi-vs-Hindi disambiguation when Whisper labels Devanagari speech as Hindi.
- **Prompt-Only Domain Guardrails:** Handled strictly inside the LLM system prompt (no separate classifier or hardcoded crop keyword blocklist). Allows raw/farmer-yielded crops (including local names like *kanda*, *batata*, *kapas*, *bhav*) and follow-up context across turns; politely rejects clearly non-crop requests (e.g., gold, electronics, coding) before calling Tavily.
- **Versatile Live Web Search (Tavily):** Runs up to 4 diverse queries (exact place → local/vernacular phrasing → nearby district → state/country fallback), deduplicates by URL, and ranks price-rich snippets first. Never guesses prices from LLM memory.
- **Verified Price Cards:** Displays crop, region (labeled `Nearby:` when from a surrounding district/state market), price range, `Modal` price when available, date when reported, and clickable `http(s)` source links strictly verified against Tavily results.
- **Authentication & Isolation:** JWT auth (`PyJWT` + `bcrypt`), protected & public-only routes, full **Registration** page (`/register` with name, email, password, and confirm-password validation), Login (`/login`), per-user session and audio ownership checks, and an optional **env-gated Demo Superuser** preview login.
- **Persistent MySQL Storage:** Stores users, voice sessions, internal transcripts (for follow-up context only), structured price metadata (`JSON`), and both user and assistant audio blobs (`LONGBLOB`) with `ON DELETE CASCADE`.
- **Simple, Professional UI:** Neutral light canvas, crisp `1px` borders, `Inter` with `tabular-nums`, single agricultural green accent (`#1f6f43`), animated processing indicator, responsive mobile drawer, and `<ErrorBoundary>`.

---

## Model Routing

All stages are routed cleanly in [backend/app/llm/router.py](backend/app/llm/router.py) and [backend/app/llm/voice.py](backend/app/llm/voice.py):

| Stage | Primary | Fallback(s) |
| :--- | :--- | :--- |
| **Speech-to-Text (STT)** | **Groq** `whisper-large-v3-turbo` | Groq `whisper-large-v3` → Gemini (`LLM_MODEL`) audio transcription |
| **Guardrail & Multi-Query Builder** | **Gemini** (`LLM_MODEL`, e.g., `gemini-3.5-flash-lite`) | Groq `qwen/qwen3.8-27b` |
| **Live Web Search** | **Tavily** multi-query search (`timeout=20`) | Exact → local phrasing → nearby district → state/country |
| **Final Answer Framing** | **Groq** `qwen/qwen3.8-27b` | Groq `openai/gpt-oss-120b` → Gemini (`LLM_MODEL`) |
| **Text-to-Speech (TTS)** | **Edge Neural TTS** (Indian voices: `mr-IN-ManoharNeural`, `hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`, `gu-IN-DhwaniNeural`, `bn-IN-TanishaaNeural`, `ta-IN-PallaviNeural`, `te-IN-ShrutiNeural`, `kn-IN-SapnaNeural`, `ml-IN-SobhanaNeural`, `ur-IN-GulNeural`, etc.) | **gTTS** HTTP fallback (all Indian languages incl. Punjabi). Optional Groq `canopylabs/orpheus-v1-english` for English when `GROQ_TTS_ENABLED=true` after accepting terms in Groq Console. |

> *Note:* Gemini TTS models were not exposed on the `v1beta` endpoint for the key used during setup, and Groq Orpheus is English-only and requires org terms acceptance — so Edge Neural TTS with `gTTS` fallback is the active multilingual default.

---

## Tech Stack

- **Backend:** FastAPI, Python 3.14, LangChain (`langchain-core`, `langchain-google-genai`, `langchain-openai`, `langchain-groq`), `groq`, `google-genai`, `tavily-python`, `edge-tts`, `gTTS`, `python-multipart`, `PyJWT`, `bcrypt`
- **Database:** MySQL 8.0 (`utf8mb4` / `utf8mb4_unicode_ci`), SQLAlchemy, `PyMySQL`
- **Frontend:** React 18 (JavaScript), Vite 6, React Router DOM 7, Axios, plain CSS custom properties

---

## Project Structure

```text
shetkari-awaaz-/
├── .env                          # Single global config file (gitignored; no subfolder .env files)
├── .gitignore
├── plan.md                       # Architecture notes
├── README.md
├── backend/
│   ├── schema.sql                # Creates MySQL database shetkari_awaaz (utf8mb4)
│   ├── requirements.txt
│   └── app/
│       ├── main.py               # FastAPI app, lifespan table init & demo seed, CORS, error handlers
│       ├── config.py             # Reads root .env via pydantic-settings
│       ├── database.py           # SQLAlchemy engine (pool_pre_ping, connect_timeout=5)
│       ├── models.py             # User, ChatSession, ChatMessage, ChatMessageAudio
│       ├── schemas.py            # Pydantic API & LLM structured output schemas
│       ├── auth.py               # bcrypt hashing, PyJWT encode/decode, get_current_user
│       ├── llm/
│       │   ├── router.py         # Guardrail & final-answer model routing
│       │   ├── voice.py          # Multilingual STT & TTS routing
│       │   ├── prompts.py        # Short token-optimized guardrail & grounding prompts
│       │   ├── search.py         # Versatile multi-query Tavily search
│       │   └── chain.py          # End-to-end voice pipeline + URL verification
│       └── routers/
│           ├── auth.py           # /api/auth/*
│           └── chat.py           # /api/chat/* (voice-only + audio streaming)
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js            # envDir: ".." (reads VITE_* from root .env)
    └── src/
        ├── main.jsx              # Mounts <ErrorBoundary><App /></ErrorBoundary>
        ├── App.jsx               # Public-only & protected routes
        ├── index.css             # Minimal neutral theme & loading animations
        ├── api/axios.js          # Bearer token, 401 handler, getApiErrorMessage()
        ├── i18n/translations.js  # English, Hindi, and Marathi UI copy
        ├── context/
        │   ├── AuthContext.jsx
        │   └── LanguageContext.jsx
        ├── utils/
        │   └── audioPlayer.js    # Shared user-gesture-unlocked Audio element
        ├── components/
        │   ├── ErrorBoundary.jsx
        │   ├── ProtectedRoute.jsx
        │   ├── LanguageSwitcher.jsx
        │   ├── Sidebar.jsx
        │   ├── ChatWindow.jsx
        │   ├── VoiceMessageItem.jsx
        │   └── VoiceControls.jsx
        └── pages/
            ├── Login.jsx
            ├── Register.jsx
            └── ChatPage.jsx
```

---

## Database Schema (MySQL)

Tables are created automatically by SQLAlchemy on backend startup once the `shetkari_awaaz` database exists:

- **`users`:** `id`, `name`, `email` (unique, indexed), `password_hash`, `is_superuser`, `created_at`
- **`chat_sessions`:** `id`, `user_id` (FK → `users.id`), `title`, `created_at`, `updated_at`
- **`chat_messages`:** `id`, `session_id` (FK → `chat_sessions.id`), `role` (`user` / `assistant`), `content` (internal transcript for follow-up context), `metadata_json` (MySQL `JSON`: price, modal, currency, unit, `market_scope`, `as_of_date`, verified `sources`, `language`, model routing trace), `created_at`
- **`chat_message_audio`:** `message_id` (PK/FK → `chat_messages.id`), `mime_type`, `data` (`LONGBLOB`)

All foreign keys use `ON DELETE CASCADE`.

---

## API Endpoints

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Health check |
| `POST` | `/api/auth/register` | Public | Register a new user (`409` on duplicate email) |
| `POST` | `/api/auth/login` | Public | Sign in and receive JWT (supports `.local` emails) |
| `GET` | `/api/auth/me` | JWT | Verify token and return current user profile |
| `GET` | `/api/auth/demo-status` | Public | Check if demo superuser preview login is enabled |
| `POST` | `/api/auth/demo-login` | Public (env-gated) | Issue JWT for demo superuser (`404` when disabled) |
| `GET` | `/api/chat/sessions` | JWT | List authenticated user's voice sessions |
| `POST` | `/api/chat/sessions` | JWT | Create a new voice session |
| `GET` | `/api/chat/sessions/{session_id}` | JWT | Get session messages (owner only; `404` otherwise) |
| `DELETE` | `/api/chat/sessions/{session_id}` | JWT | Delete session, messages, and audio blobs |
| `POST` | `/api/chat/sessions/{session_id}/voice` | JWT | Upload `audio` + `language` (`multipart/form-data`, max 15 MB) and receive voice reply + metadata |
| `GET` | `/api/chat/messages/{message_id}/audio` | JWT | Stream stored audio blob (owner only; `401`/`404` otherwise) |

*(The legacy text message `POST /api/chat/sessions/{id}/messages` endpoint has been removed.)*

---

## Setup & Local Run

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Node.js 18+ and npm
- MySQL 8.0 running locally
- API keys for **Gemini** (or OpenAI/Groq), **Groq**, and **Tavily**

### 1. Create the MySQL Database
Run [backend/schema.sql](backend/schema.sql) once in MySQL:
```sql
CREATE DATABASE IF NOT EXISTS shetkari_awaaz
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 2. Configure the Single Root `.env`
Create `.env` in the **project root** (do not create `.env` files inside `backend/` or `frontend/`). Vite reads `VITE_*` values via `envDir: ".."`, so non-`VITE_` secrets are never exposed to the browser.

```env
# Auth / JWT
SECRET_KEY=replace-with-a-long-random-secret-key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# MySQL Database
DATABASE_URL=mysql+pymysql://root:your-mysql-password@localhost:3306/shetkari_awaaz?charset=utf8mb4

# Guardrail / Query Builder LLM (gemini | openai | groq)
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=your-gemini-api-key

# Groq (final answer framing + Whisper STT + optional English TTS)
GROQ_API_KEY=your-groq-api-key
# Optional overrides:
# GROQ_CHAT_MODEL=qwen/qwen3.8-27b
# GROQ_CHAT_FALLBACK_MODEL=openai/gpt-oss-120b
# GROQ_STT_MODEL=whisper-large-v3-turbo
# GROQ_STT_FALLBACK_MODEL=whisper-large-v3
# GROQ_TTS_ENABLED=false

# Tavily Real-Time Web Search
TAVILY_API_KEY=your-tavily-api-key
TAVILY_SEARCH_DEPTH=basic
TAVILY_MAX_RESULTS=5

# CORS
FRONTEND_URL=http://localhost:5173

# Frontend API URL (optional; defaults to http://localhost:8000)
# VITE_API_BASE_URL=http://localhost:8000

# Optional local demo superuser (set false in production)
DEMO_SUPERUSER_ENABLED=true
DEMO_SUPERUSER_NAME=Demo Superuser
DEMO_SUPERUSER_EMAIL=admin@shetkari.local
DEMO_SUPERUSER_PASSWORD=your-demo-password
```

> **Tip:** Generate a strong `SECRET_KEY` with:
> `python -c "import secrets; print(secrets.token_urlsafe(48))"`
>
> **Note:** After editing root `.env`, restart `uvicorn` because `--reload-dir app` only watches `backend/app/`.

### 3. Start the Backend (FastAPI)
From `backend/`:
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\uvicorn.exe app.main:app --reload --reload-dir app --port 8000
```
*(Always pass `--reload-dir app` so WatchFiles does not reload on `.venv` files. Calling `.venv\Scripts\...` directly avoids PowerShell execution-policy errors with `Activate.ps1`.)*

### 4. Start the Frontend (React + Vite)
From `frontend/`:
```powershell
npm install
npm run dev
```

### 5. Open the App
- Open `http://localhost:5173` (allow microphone access when prompted).
- Register a new account at `/register`, sign in at `/login`, or click **Continue as Demo Superuser** when `DEMO_SUPERUSER_ENABLED=true`.
- Pick `English`, `हिन्दी`, or `मराठी` (or `Auto-detect` / another Indian voice language), tap the microphone button, ask your question, and tap again to send.

---
