# Shetkari Awaaz — Project Plan & Architecture

A clean, authenticated **chatbot-style** web app where users ask for **real-time market prices of farmer-yielded crops** by **region** (e.g., *"onion price in Baramati"*, *"potato price in America"*, and follow-ups like *"what about tomato?"*).

- **Experience:** Full chatbot interface with per-user chat history sidebar and conversation context.
- **Guardrails:** Handled strictly through the **LLM prompt** (no separate classifier or hardcoded crop keyword list).
- **Live Data:** Prices come from **real-time web search via the Tavily API** — never from LLM memory.
- **Database:** **MySQL 8.0** (`utf8mb4` / `utf8mb4_unicode_ci`) via SQLAlchemy + `PyMySQL`.
- **Auth:** Real JWT authentication (`PyJWT` + `bcrypt`) on all app routes, plus an **env-gated Demo Superuser** option for local preview.
- **Config:** Single root `.env` shared by backend and frontend (no subfolder `.env` or `.env.example` files).
- **UI Style:** Simple, calm, and professional (no flashy AI-generated gradients or clutter).

---

## 1. Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Backend** | FastAPI (Python 3.14) | REST API, validation, dependency injection, error handlers |
| **AI / Orchestration** | LangChain (`langchain-core`, `langchain-google-genai`, `langchain-openai`, `langchain-groq`) | Prompt-based guardrails, follow-up resolution, parsing Tavily results into structured JSON |
| **Live Web Search** | Tavily API (`tavily-python`) | Real-time internet search for current crop/mandi prices & source links |
| **Auth** | `PyJWT` + `bcrypt` | Stateless JWT authentication & password hashing |
| **Database** | MySQL + SQLAlchemy + `PyMySQL` | Users, chat sessions, and chat messages (`JSON` metadata column, `utf8mb4`) |
| **Frontend** | React 18 (JavaScript, Vite 6) | SPA chatbot UI with plain CSS custom properties |
| **Routing & HTTP** | React Router DOM 6 + Axios | Protected/public-only routes & Bearer JWT interceptors |

---

## 2. Folder Structure

```text
shetkari-awaaz-/
├── .env                         # Single global config (gitignored; no subfolder .env files)
├── .gitignore
├── README.md
├── plan.md
├── backend/
│   ├── schema.sql               # Creates MySQL database shetkari_awaaz (utf8mb4)
│   ├── requirements.txt
│   └── app/
│       ├── main.py              # FastAPI app, lifespan DB init + demo seed, CORS, error handlers
│       ├── config.py            # Loads ROOT_DIR/.env via pydantic-settings
│       ├── database.py          # SQLAlchemy engine (pool_pre_ping, connect_timeout=5)
│       ├── models.py            # User, ChatSession, ChatMessage ORM models
│       ├── schemas.py           # Pydantic API & LLM structured output schemas
│       ├── auth.py              # bcrypt hashing, PyJWT encode/decode, get_current_user
│       ├── llm/
│       │   ├── prompts.py       # Guardrail + follow-up prompt & Tavily grounding prompt
│       │   ├── search.py        # TavilyClient search wrapper (timeout=20)
│       │   └── chain.py         # Validate → Search → Grounded Extract + URL verification
│       └── routers/
│           ├── auth.py          # /api/auth/* (register, login, me, demo-status, demo-login)
│           └── chat.py          # /api/chat/* protected session & message endpoints
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js           # envDir: ".." (reads VITE_* from root .env)
    └── src/
        ├── main.jsx             # Mounts <ErrorBoundary><App /></ErrorBoundary>
        ├── index.css            # Neutral minimal theme (no gradients/glassmorphism)
        ├── App.jsx              # Route definitions
        ├── api/axios.js         # Bearer token, 401 handler, getApiErrorMessage()
        ├── context/AuthContext.jsx
        ├── components/
        │   ├── ErrorBoundary.jsx    # Prevents blank screen on unexpected render errors
        │   ├── ProtectedRoute.jsx   # ProtectedRoute & PublicOnlyRoute wrappers
        │   ├── Sidebar.jsx          # New chat, thread list, delete, user + Superuser label, logout
        │   ├── ChatWindow.jsx       # Empty state starters, message list, loading, auto-scroll
        │   ├── MessageItem.jsx      # Bubbles, inline price card, http(s)-only source links
        │   └── ChatInput.jsx        # Enter-to-send composer (Shift+Enter newline)
        └── pages/
            ├── Login.jsx            # Standard login + env-gated "Continue as Demo Superuser"
            ├── Register.jsx         # Account registration
            └── ChatPage.jsx         # Two-pane chatbot workspace (protected)
```

---

## 3. Core Pipeline: Prompt Guardrails, Context & Tavily Search

Each chat turn runs a **two-step LangChain pipeline** (`backend/app/llm/chain.py`) supporting `gemini`, `openai`, or `groq` (configured via `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`):

1. **Step 1 — Guardrail, Follow-up Context & Query Builder (Prompt Only):**
   - Receives the last **6 prior messages** as proper LangChain message roles (`HumanMessage` / `AIMessage`) — never concatenated into `SystemMessage` — preventing prompt injection.
   - Allows **only** raw farmer-yielded crop price requests with a clear region (direct or resolved from follow-up context).
   - Politely rejects non-crop queries (electronics, gold, fuel, stocks, processed foods, coding, general chat) and stops **before** calling Tavily.
   - Output schema (`QueryValidation`): `is_valid_query`, `reply_if_invalid`, `crop`, `region`, `search_query`.

2. **Step 2 — Real-Time Web Search (Tavily API):**
   - Runs **only** when `is_valid_query == True`.
   - Calls `TavilyClient.search(search_depth, max_results, include_answer=False, timeout=20)`.
   - Never falls back to LLM memory — if Tavily returns no snippets, returns `type: "no_data"`.

3. **Step 3 — Grounded Price Extraction (LLM Parser Only):**
   - Feeds **only** Tavily snippets and URLs into `GROUNDING_SYSTEM_PROMPT`.
   - Extracts `data_found`, `reply_text` (1–2 concise sentences), `crop`, `region`, `price_min`, `price_max`, `currency`, `unit`, `as_of_date`, and `sources`.
   - `_filter_verified_sources()` drops any URL not actually returned by Tavily.

---

## 4. Database Models (MySQL / SQLAlchemy)

Charset/collation: `utf8mb4` / `utf8mb4_unicode_ci` (supports multilingual crop names and source titles). Foreign keys use `ON DELETE CASCADE`.

- **`users`:** `id`, `name`, `email` (unique, indexed), `password_hash`, `is_superuser` (bool, default `false`), `created_at`
- **`chat_sessions`:** `id`, `user_id` (FK → `users.id`), `title` (auto-set from first user message), `created_at`, `updated_at`
- **`chat_messages`:** `id`, `session_id` (FK → `chat_sessions.id`), `role` (`"user"` | `"assistant"`), `content` (text), `metadata_json` (nullable MySQL `JSON` storing `type`, `data_found`, price fields, `as_of_date`, and verified Tavily `sources`), `created_at`

---

## 5. Backend API & Reliability

### Endpoints
| Method | Route | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | `EmailStr` validation, `bcrypt` hash, create user (`409` on duplicate), return JWT |
| `POST` | `/api/auth/login` | Public | Accepts standard & `.local` email (`str`), verifies password, return JWT |
| `GET` | `/api/auth/me` | **JWT** | Validate Bearer token & return current user profile |
| `GET` | `/api/auth/demo-status` | Public | Reports whether demo superuser login is enabled |
| `POST` | `/api/auth/demo-login` | Public (env-gated) | Issues real signed JWT for seeded superuser (`404` if disabled) |
| `GET` | `/api/chat/sessions` | **JWT** | List authenticated user's chat threads (newest first) |
| `POST` | `/api/chat/sessions` | **JWT** | Create a new chat session |
| `GET` | `/api/chat/sessions/{session_id}` | **JWT** | Fetch messages (owner check; `404` for other users) |
| `DELETE` | `/api/chat/sessions/{session_id}` | **JWT** | Delete session & cascaded messages (owner check; `204`) |
| `POST` | `/api/chat/sessions/{session_id}/messages` | **JWT** | Validate (`2–300` chars) → Guardrail → Tavily → Extract → Save & return turn |
| `GET` | `/api/health` | Public | Health check |

### Security & Error Handling
- Passwords hashed with `bcrypt` (`verify_password` catches malformed hashes safely).
- JWT signed with `SECRET_KEY` (`HS256`), `sub` + `exp` + `iat` claims; `Depends(get_current_user)` returns `401` on missing, invalid, or expired tokens.
- Per-user ownership check (`session.user_id == current_user.id`) on every chat route.
- CORS automatically allows both `localhost` and `127.0.0.1` variants of `FRONTEND_URL`.
- Custom `SQLAlchemyError` (`503`) and catch-all `Exception` (`500`) handlers return JSON **with CORS headers** so browsers never report misleading CORS errors on backend failures.
- Demo superuser defaults to `false` in `config.py` and is auto-seeded in `main.py` lifespan only when `DEMO_SUPERUSER_ENABLED=true`.
- Output schemas (`UserOut.email`, `DemoStatusResponse.email`) use `str` so `.local` preview emails never trigger validation `500` errors.

---

## 6. Frontend Design (React JS — Simple & Professional Chatbot)

### UI Direction
- **Layout:** Two-pane workspace — compact left **Sidebar** (`264px`, collapsible drawer on mobile) + centered reading-width **Chat Pane** (`max-width: 768px`).
- **Palette:** Light neutral canvas (`#f8f9fa`), white cards with `1px` borders (`#e5e7eb`), dark slate text, and one muted agricultural green accent (`#1f6f43`).
- **Typography:** `Inter` / system sans-serif with `tabular-nums` for prices; no gradients, glassmorphism, glowing effects, or emojis.
- **Safety & UX:**
  - `getApiErrorMessage()` safely formats string errors, FastAPI `422` validation arrays, and network failures (prevents React object-child crashes).
  - `<ErrorBoundary>` wraps the entire app.
  - `MessageItem` renders clickable source links only for `http://` / `https://` URLs.
  - `ChatPage` uses a `skipLoadForSessionRef` guard so creating a new chat and immediately sending the first message never flashes or drops the optimistic message.

### Routes & JWT Auth Flow
| Path | Access | Component | Behavior |
| :--- | :--- | :--- | :--- |
| `/login` | Public only | `Login.jsx` | Redirects to `/` when logged in; shows **Continue as Demo Superuser** if enabled |
| `/register` | Public only | `Register.jsx` | Redirects to `/` when logged in |
| `/` | **Protected** | `ChatPage.jsx` | New/active chatbot workspace |
| `/chat/:sessionId` | **Protected** | `ChatPage.jsx` | Loads specific owned chat thread |
| `*` | Fallback | Redirect | Unauthenticated → `/login`, authenticated → `/` |

- `AuthContext` stores the JWT in `sessionStorage` and verifies it on startup via `GET /api/auth/me`.
- Axios request interceptor attaches `Authorization: Bearer <token>`; response interceptor clears auth state and redirects on `401` (excluding login/register/demo-login attempts).

---

## 7. Single Root `.env` Variables

```env
# Auth / JWT
SECRET_KEY=replace-with-a-long-random-secret-key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# MySQL Database
DATABASE_URL=mysql+pymysql://root:your-password@localhost:3306/shetkari_awaaz?charset=utf8mb4

# LLM Provider: gemini | openai | groq
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=your-llm-api-key

# Tavily Real-Time Web Search
TAVILY_API_KEY=your-tavily-api-key
TAVILY_SEARCH_DEPTH=basic
TAVILY_MAX_RESULTS=5

# CORS
FRONTEND_URL=http://localhost:5173

# Optional local demo superuser (set false in production)
DEMO_SUPERUSER_ENABLED=true
DEMO_SUPERUSER_NAME=Demo Superuser
DEMO_SUPERUSER_EMAIL=admin@shetkari.local
DEMO_SUPERUSER_PASSWORD=your-demo-password
```

*(Frontend defaults `VITE_API_BASE_URL` to `http://localhost:8000` if omitted. Note: changing `.env` requires restarting uvicorn because `--reload-dir app` only watches `backend/app/`.)*

---

## 8. Run & Status

### Local Run Commands
```powershell
# Backend (from backend/)
.venv\Scripts\uvicorn.exe app.main:app --reload --reload-dir app --port 8000

# Frontend (from frontend/)
npm run dev
```

### Current Status
- [x] Backend core, MySQL `shetkari_awaaz` database, `users` / `chat_sessions` / `chat_messages` tables (`utf8mb4`)
- [x] JWT auth (`bcrypt` + `PyJWT`), protected routes, cross-user session isolation, env-gated demo superuser
- [x] Two-step LangChain pipeline (`gemini-3.5-flash-lite`) + live Tavily search + URL verification
- [x] Single root `.env` shared by backend and Vite frontend (no subfolder `.env` / `.env.example` files)
- [x] Simple, professional React chatbot UI with `ErrorBoundary` and safe `422` error formatting
- [x] End-to-end verified: health, demo-login, JWT `/me`, live onion price in Baramati with source URL, non-crop rejection (`gold price in mumbai`), follow-up grounding, session persistence & deletion, and Vite production build
- [ ] Before production: replace placeholder `SECRET_KEY`, set `DEMO_SUPERUSER_ENABLED=false`, and move JWT to `HttpOnly; Secure; SameSite` cookies
