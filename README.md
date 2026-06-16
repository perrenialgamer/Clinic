# 🦷 Narayani Dental Clinic — Practice Management System (PMS)

A **modular, secure, full-stack web application** for managing a dental
practice: patients, appointments, clinical records (with a tooth chart),
prescriptions & invoices (PDF), file/radiograph storage, expenses, AI
decision-support and patient messaging.

Built **mostly in Python** (FastAPI), it runs unchanged on a **clinic laptop**
(SQLite, zero config) or in the **cloud** (PostgreSQL + Docker).

---

## ✨ Highlights

| Property (from the PRD) | How it's delivered |
|---|---|
| **Web app** | FastAPI + server-rendered Tailwind UI; JSON API included |
| **Mostly Python** | 100% Python backend & UI (Jinja2); only a few lines of vanilla JS for the tooth chart |
| **Scalable** | Stateless app, connection-pooled DB, pagination, indexed columns, runs with multiple Uvicorn workers |
| **Modular** | Clear layers: `models → schemas → services → api/web`; pluggable storage / AI / messaging backends |
| **Very secure** | bcrypt passwords, JWT sessions in HttpOnly cookies, RBAC, CSRF protection, security headers, rate limiting, audit log, upload validation — see [Security](#-security) |
| **Local & cloud** | One `DATABASE_URL` switches SQLite ⇆ PostgreSQL; Dockerfile + docker-compose included |

---

## 🚀 Quick start (local, 60 seconds)

> Requires **Python 3.11+** (tested on 3.12 / 3.13).

```bash
# 1. Create a virtual environment & install
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS/Linux
pip install -r requirements.txt

# 2. Configure (copy the sample env; defaults use a local SQLite DB)
copy .env.example .env            # Windows
# cp .env.example .env            # macOS/Linux

# 3. Create tables + the first admin (add --demo for sample data)
python -m scripts.seed --demo

# 4. Run
python run.py
```

Open **http://127.0.0.1:8000** and log in.

**Demo logins** (created by `--demo`):

| Role | Email | Password |
|---|---|---|
| Admin | `admin@narayanidental.example` | `ChangeMe!2026` |
| Doctor | `doctor@narayanidental.example` | `Doctor!2026` |
| Receptionist | `reception@narayanidental.example` | `Reception!2026` |

> ⚠️ Change these in `.env` (and via the UI) before any real use.

Interactive API docs (development only): **http://127.0.0.1:8000/docs**

---

## ☁️ Cloud / production deployment

### Option A — Docker Compose (app + PostgreSQL)

```bash
# Set a strong secret first
export SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(64))")
docker compose up --build
```

App on `http://localhost:8000`, backed by PostgreSQL. Files persist in a Docker
volume. Put it behind a TLS-terminating reverse proxy (Caddy/Nginx/cloud LB) and
set `COOKIE_SECURE=true` + `ENVIRONMENT=production`.

### Option B — Any Python host (Render, Railway, Fly.io, a VM…)

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql+psycopg://user:pw@host:5432/clinic"
export SECRET_KEY="<strong-random-string>"
export ENVIRONMENT=production COOKIE_SECURE=true
python -m scripts.seed
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Switching databases is **only** a change to `DATABASE_URL` — no code changes.

---

## 🧱 Architecture

```
app/
├── main.py            # App assembly: middleware, routers, startup
├── core/              # Cross-cutting concerns
│   ├── config.py      #   Typed settings from env / .env
│   ├── database.py    #   Engine + session (SQLite or PostgreSQL)
│   ├── security.py    #   bcrypt hashing + JWT
│   ├── deps.py        #   Auth + RBAC dependencies
│   ├── csrf.py        #   CSRF for the web forms
│   ├── middleware.py  #   Security headers
│   ├── audit.py       #   Audit-log helper
│   └── templates.py   #   Jinja2 environment
├── models/            # SQLAlchemy ORM (users, patients, appointments, …)
├── schemas/           # Pydantic request/response models
├── services/          # Business logic — all PLUGGABLE
│   ├── storage.py     #   local  ⇆ S3-compatible
│   ├── pdf.py         #   prescriptions & invoices
│   ├── messaging.py   #   console ⇆ SMTP ⇆ Twilio (WhatsApp/SMS)
│   └── ai/            #   Anthropic ⇆ OpenAI ⇆ Perplexity ⇆ null
├── api/               # JSON REST API (/api/*) — one router per domain
└── web/               # Server-rendered UI (Jinja2 + Tailwind)
scripts/seed.py        # DB init + first admin (+ optional demo data)
tests/                 # pytest suite
Dockerfile, docker-compose.yml
```

**Why this is modular:** to add a feature you typically touch one model, one
schema, one router — nothing else. To add a new AI provider or storage backend,
you write a single class implementing a small interface; no route changes.

---

## 👥 Roles & permissions (RBAC)

A simple, auditable hierarchy — **admin ⊇ doctor ⊇ receptionist**:

| Capability | Receptionist | Doctor | Admin |
|---|:--:|:--:|:--:|
| Patients (add/edit), appointments, invoices, messaging, file uploads | ✅ | ✅ | ✅ |
| Delete patient | — | ✅ | ✅ |
| Clinical notes / tooth chart, prescriptions, AI case & Rx support | — | ✅ | ✅ |
| User management, expenses, finance dashboard, AI marketing | — | — | ✅ |

Enforced centrally in `app/core/deps.py` and applied to **both** the API and the
web UI.

---

## 🔐 Security

Defence in depth, appropriate for handling patient data:

- **Passwords** — bcrypt with per-password salt; never stored or logged in plain text.
- **Sessions** — short-lived JWTs in **HttpOnly, SameSite=Lax** cookies (Bearer tokens also accepted for API clients).
- **RBAC** — every endpoint declares the minimum role required.
- **CSRF** — signed double-submit token on all state-changing web forms.
- **Security headers** — CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, and HSTS in production.
- **Rate limiting** — login and AI/messaging endpoints are throttled per IP (anti brute-force / abuse).
- **Upload safety** — content-type allow-list, size cap, path-traversal-proof storage keys.
- **Audit log** — logins (success/failure) and every create/update/delete recorded with user + IP.
- **Least surface** — interactive API docs disabled in production; app container runs as a non-root user.
- **Secrets** — all via environment; `.env` is git-ignored.

> See [`SECURITY.md`](SECURITY.md) for the threat model and hardening checklist.

---

## 🤖 AI integration (optional, multi-provider)

Configure any of Anthropic / OpenAI / Perplexity via `.env`. With **no key**, the
app uses a safe "null" provider that returns a clear placeholder, so the workflow
never breaks. AI is used for:

- **Case suggestions** (differentials, investigations, red flags) — *decision-support only*.
- **Prescription validation** (interactions, dosing, contraindications).
- **Marketing content** (captions, hashtags, post ideas) — admin only.

All clinical output carries a "review by a licensed clinician" disclaimer.

---

## 💬 Messaging (optional)

`console` (default, zero-cost — logs messages), `smtp` (email), or `twilio`
(WhatsApp/SMS). One-click reminder/greeting/follow-up templates included.

---

## 🧪 Tests

```bash
pytest
```

Covers password hashing, login, RBAC enforcement, patient CRUD/search, invoice
math + PDF output, prescription role-gating, CSRF, security headers and the web
login flow. (13 tests, isolated in-memory DB.)

---

## ⚙️ Configuration reference

Every setting lives in `.env` — see [`.env.example`](.env.example) for the full,
commented list (database, secret key, storage, AI keys, messaging, clinic
branding, CORS).

---

## 🗺️ Roadmap (from the PRD's future enhancements)

- Patient self-service portal
- Inventory management (materials/medicines)
- Insurance & billing integration
- React Native mobile app
- Multi-clinic / franchise mode
- RVG deep-link launcher (EzDent-i / EzIndia) with patient context

---

## 📄 License

Provided to **Narayani Dental Clinic**. See [`LICENSE`](LICENSE).

---

*A plain-English log of everything that was built is in
[`WHAT_I_DID.md`](WHAT_I_DID.md).*
