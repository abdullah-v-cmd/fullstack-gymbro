# 💪 Muscle Bros — Full-Stack Web Application

A production-grade platform for **Muscle Bros**, a UK youth-empowerment charity that uses
weight training, free supplements and mentorship to keep young men off the streets and
build disciplined, purposeful lives.

> **Theme:** Warm Gym — a light, cream/sand palette with **terracotta** + **forest-green**
> accents (no more dark/black template).

---

## 🧱 Tech Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14 (App Router) · TypeScript · Tailwind CSS · Framer Motion |
| Backend | FastAPI · SQLAlchemy (async) · PostgreSQL · Redis |
| Auth | JWT access + refresh tokens · **bcrypt** password hashing |
| AI | **Groq** (`llama-3.3-70b-versatile`) — public support assistant |
| Email | Gmail SMTP via `aiosmtplib` (async, background) |
| DevOps | Docker Compose · APScheduler (expiry job) |

---

## 🚀 Quick Start (local)

> Requires: Docker Desktop running, Python 3.11, Node 18+.

### 1. Start Postgres + Redis
```bash
docker compose up -d db redis
```

### 2. Backend (FastAPI on :8001)
```bash
cd backend
python -m venv .venv
./.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # macOS/Linux
.venv/Scripts/python -m uvicorn app.main:app --port 8001 --reload
```
Tables auto-create and seed on first boot (admin, 3 plans, blog posts, sample messages).

### 3. Frontend (Next.js on :3001)
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3001** · API docs at **http://localhost:8001/docs**

> **Ports** are 5433 (db), 6380 (redis), 8001 (api), 3001 (web) to avoid clashing with
> other local projects. Change them in `docker-compose.yml` / `.env` / `.env.local` if needed.

### One-command (all in Docker)
```bash
docker compose up --build
```

---

## 🔑 Default Admin

| Field | Value |
|---|---|
| URL | **http://localhost:3001/admin** (hidden — no nav link, URL only) |
| Email | `abdullah2w1w@gmail.com` |
| Password | `Admin@123` |

Change it any time at **Admin → Settings**.

---

## ✨ Features

- **User accounts** — self-service register + login (bcrypt-hashed passwords).
- **Subscriptions** — buy, extend, and cancel plans; emails fire on every change.
- **Email automation (SMTP)** — welcome, subscription confirmation, admin notification,
  cancellation, and expiry emails — all sent in the background (fast responses).
- **AI Support Assistant** — floating chat on every page, for **everyone** (account or not),
  powered by Groq; escalates to a contact form ("talk to a human") that lands in the admin inbox.
- **Blog** — public blog + full admin editor.
- **Admin panel (URL-only)** — dashboard, subscriptions CRUD + CSV export, message replies,
  full user management (create / edit / promote / deactivate / reset-password / delete),
  blog management, and admin self change-password.
- **Performance** — `next/image` (lazy WebP), Redis caching on plans, gzip, skeleton loaders,
  self-hosted fonts via `next/font`, background email so checkout never blocks.
- **Security** — JWT auth + refresh rotation, Redis-backed rate limiting, role guards.

---

## 🗂️ Structure

```
bro2fullstack/
├── backend/            FastAPI app (models, schemas, routers, services, tasks)
│   ├── app/
│   ├── smoke_test.py   end-to-end API test (57 checks)
│   └── requirements.txt
├── frontend/           Next.js 14 app (app/, components/, lib/)
├── docker-compose.yml
├── .env / .env.example
└── README.md
```

---

## 🧪 Testing

With the backend running:
```bash
cd backend && .venv/Scripts/python smoke_test.py
```
Exercises every endpoint + the Groq chatbot (57 assertions).

---

## ⚠️ Security note

The local `.env` (gitignored) contains live Groq + Gmail credentials for development.
**Rotate them before going public** and never commit `.env`.
