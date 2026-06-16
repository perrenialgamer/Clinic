# What I Built — in plain English

This document explains, without jargon, everything that was created for your
**Dental Clinic Management System**, why each decision was made, and how to use
it. If you read only one file, read this one.

---

## 1. The short version

You gave me a detailed requirements document (PRD) for a dental clinic web app.
I built a **working application** that you can run on your own computer right now,
or deploy to the cloud later. It covers patients, appointments, clinical notes
with a tooth chart, prescriptions and invoices (as printable PDFs), file/X-ray
storage, expenses, staff/role management, optional AI assistance, and patient
messaging.

It is written **almost entirely in Python**, it is **modular** (easy to extend),
**scalable**, and built to be **secure** with patient data in mind. It runs the
same way on a **local PC** and in the **cloud** — the only thing that changes is
one line of configuration.

**It is tested and verified working** — 13 automated tests pass, and I ran the
real app end-to-end (logged in, viewed the dashboard, opened a patient, generated
PDFs).

---

## 2. What it can do today (mapped to your PRD)

| Your requirement | Status | Where it lives |
|---|---|---|
| Secure login + roles (Admin/Doctor/Receptionist) | ✅ Done | `app/api/auth.py`, `app/core/deps.py` |
| Admin user management (add / deactivate) | ✅ Done | `app/api/users.py`, `/users` page |
| Patient records (add/edit/delete, search) | ✅ Done | `app/api/patients.py`, `/patients` |
| Detailed patient form (history, allergies, etc.) | ✅ Done | patient detail page |
| Appointments & scheduling | ✅ Done | `app/api/appointments.py`, `/appointments` |
| Prescriptions as PDF (clinic branding) | ✅ Done | `app/api/prescriptions.py`, `app/services/pdf.py` |
| Invoices as PDF (line items, balance) | ✅ Done | `app/api/invoices.py` |
| Tooth chart (FDI) + timestamped notes | ✅ Done | patient detail page (32-tooth chart) |
| Upload radiographs / photos / scans | ✅ Done | `app/api/files.py` (validated uploads) |
| AI: case suggestions, Rx validation, marketing | ✅ Done (multi-provider, optional) | `app/services/ai/` |
| Messaging: WhatsApp / SMS / email + templates | ✅ Done (pluggable, free console default) | `app/services/messaging.py` |
| Expense management + reporting | ✅ Done | `app/api/expenses.py`, `/expenses` |
| Dashboard with insights (inflow, finance) | ✅ Done | `/dashboard`, `app/api/dashboard.py` |
| Cloud-first **and** local deployment | ✅ Done | SQLite/Postgres + Docker |
| Secure, scalable, modular | ✅ Done | see security & architecture below |

**Things deliberately left as "ready to wire up" (need your accounts/keys):**

- **AI** works the moment you paste an API key (Anthropic/OpenAI/Perplexity) into
  `.env`. Without a key it returns a clear placeholder so nothing breaks.
- **WhatsApp/SMS/email** works the moment you add SMTP or Twilio details. By
  default it "logs" messages (free, no account needed) so you can demo it.
- **RVG / EzIndia desktop integration** is a desktop-software hook that depends on
  your specific machine; I left it as a documented future step (it can't be done
  purely in a web app without the local launcher). File uploads cover storing the
  resulting X-rays today.

---

## 3. How I chose the technology (and why)

- **Python + FastAPI** for the backend — you asked for "mostly Python." FastAPI is
  modern, fast, scales well, and gives free interactive API docs.
- **Server-rendered web pages (Jinja2 + Tailwind CSS)** for the screens, instead of
  a separate React app. This keeps the project **mostly Python**, simpler to run,
  and easier for one person to maintain — while still looking clean and modern.
  (Your PRD mentioned React as an option; that remains a future possibility, and a
  JSON API is already there to support it.)
- **SQLite for local, PostgreSQL for cloud** — both via the same code. SQLite means
  you can run it with **zero database setup** on a clinic PC; PostgreSQL gives you
  scale in the cloud. You switch by changing one setting.
- **bcrypt, JWT, CSRF, security headers** — standard, well-trusted security building
  blocks rather than anything exotic.
- **Pluggable "services"** for storage, AI and messaging — so you're never locked
  into one vendor. Swapping providers is a config change, not a rewrite.

---

## 4. How the code is organised (the "modular" part)

Think of it as clean layers, each with one job:

1. **Models** (`app/models/`) — the database tables (patients, users, …).
2. **Schemas** (`app/schemas/`) — the shape of data going in/out (validation).
3. **Services** (`app/services/`) — the actual work (make a PDF, call an AI, send a
   message, save a file). These are swappable.
4. **API** (`app/api/`) — the web addresses (`/api/...`) that apps can call.
5. **Web** (`app/web/`) — the human-facing pages you click around in.
6. **Core** (`app/core/`) — shared plumbing (settings, database, security).

To add a feature you usually touch just **one file per layer** — that's what keeps
it easy to grow.

---

## 5. How security was handled (because it's patient data)

- Passwords are **hashed** (bcrypt) — even I can't read them.
- Logins use **encrypted, signed tokens** stored in cookies the browser can't leak
  to scripts.
- **Roles** are enforced everywhere: a receptionist literally cannot reach a
  doctor's or admin's actions.
- **CSRF protection** stops malicious sites from submitting forms on your behalf.
- **Security headers** harden the browser side (clickjacking, content sniffing…).
- **Rate limiting** slows down password-guessing and abuse.
- **Uploads** are checked for type and size, and stored safely.
- An **audit log** records who logged in and who changed what, with their IP.
- Secrets live in a `.env` file that is **never** committed to GitHub.

A fuller explanation is in `SECURITY.md`.

---

## 6. How to run it (recap)

**On your computer:**
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m scripts.seed --demo
python run.py
```
Then open http://127.0.0.1:8000 and log in as
`admin@narayanidental.example` / `ChangeMe!2026`.

**In the cloud:** `docker compose up --build` (full instructions in `README.md`).

---

## 7. What I tested

I wrote and ran 13 automated tests, all passing, covering:
- password hashing, login success/failure,
- role permissions (e.g. receptionist blocked from user management & deletions),
- patient create/edit/search,
- invoice totals + **real PDF** generation,
- prescriptions limited to doctors,
- CSRF rejection, security headers, and the full browser login flow.

I also started the real server and confirmed by hand: the login page, the
CSRF-protected login, the admin dashboard (including finance figures), the patient
list with demo data, and a patient's detail page with the **32-tooth chart** and
all clinical sections.

---

## 8. Honest limitations / next steps

- **AI, WhatsApp/SMS, email** are built but inactive until you add your keys.
- **RVG/EzIndia** desktop launch needs a small local helper on the clinic PC.
- This is a **strong v1 foundation**, not a 10-year-hardened product. Before going
  live with real patients I'd recommend: a proper TLS certificate, database
  backups, and a quick professional security review (the structure is built to
  make that easy).
- Database schema changes are currently applied automatically on startup; for a
  long-lived production system you'd add migrations (e.g. Alembic) — a small,
  well-understood add-on.

---

## 9. Where it lives

All code is in this repository. The two documents to read are:
- **`README.md`** — the technical guide (setup, deployment, architecture).
- **`WHAT_I_DID.md`** — this plain-English summary.
