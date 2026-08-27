# Muscle Bros — Full-Stack Membership Platform

A full-stack web platform built for a UK youth-empowerment gym and mentorship program, combining membership management, subscriptions, email automation, an AI support assistant, and an administrative dashboard.

## Highlights

- User registration and JWT authentication
- Membership/subscription workflows
- FastAPI backend with PostgreSQL and Redis
- Next.js 14 frontend with TypeScript
- Groq-powered AI support assistant
- Background email automation
- Admin dashboard and content management
- Docker Compose development environment
- Rate limiting and role-based access control

## Architecture

```text
Next.js 14 Frontend
        │
        ▼
FastAPI REST API
   ┌────┼──────────┐
   ▼    ▼          ▼
PostgreSQL Redis  Background Tasks
                  │
                  ▼
               Email / AI
```

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, Framer Motion |
| Backend | FastAPI, SQLAlchemy |
| Database | PostgreSQL |
| Cache | Redis |
| AI | Groq / LLM integration |
| Auth | JWT + bcrypt |
| DevOps | Docker Compose |

## Local Development

Requirements: Docker Desktop, Python 3.11, Node.js 18+.

```bash
docker compose up --build
```

Or run backend and frontend separately using the project instructions and environment template.

> Never commit `.env`, API keys, passwords, SMTP credentials, or other secrets. Use `.env.example` for shareable configuration.

## Testing

The repository includes an end-to-end backend smoke-test workflow covering the application's API surface and AI support integration.

## Portfolio Value

This project demonstrates **AI-integrated full-stack engineering**: API design, authentication, databases, caching, asynchronous workflows, LLM integration, frontend development, and containerized deployment.

## Author

**Abdullah Naveed** — AI / ML Engineer & Full-Stack Developer
