# Kothok

**Verified AI voice & chat agents for Bangladeshi businesses**

> Give us your website and documents. We'll build a Bangla-speaking AI voice and chat agent for your business, prove it gives the right answers, and keep it right.

A multi-tenant platform for **e-commerce shops, banks, and Islamic knowledge sites** in Bangladesh. Each business gets its own isolated agent, built from its own sources, **tested automatically** in Bangla, English, and Banglish, scored with a **Readiness Score**, and added to its website with one script tag.

**Course:** CSE-3532 Tools & Technologies for Internet Programming, IIUC
**Team:** Md Hasan Jamil · Muhammad Rahatul Islam · Md Samidul Islam

---

## Status

🚧 **Foundation stage.** Rules, documentation structure, and design are in place; the code skeleton comes next.

---

## Start here

| If you want to… | Read |
|---|---|
| Understand the product | [docs/00-overview/blueprint.md](docs/00-overview/blueprint.md) |
| See the features | [docs/00-overview/feature-plan.md](docs/00-overview/feature-plan.md) |
| Understand the system design | [docs/02-architecture/architecture.md](docs/02-architecture/architecture.md) |
| See the tasks and dates | [docs/00-overview/task-list.md](docs/00-overview/task-list.md) |
| Know who does what | [docs/00-overview/team-plan.md](docs/00-overview/team-plan.md) |
| Contribute (branches, commits, PRs) | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Use an AI coding assistant here | [AGENTS.md](AGENTS.md) |
| Write or find documentation | [docs/README.md](docs/README.md) |
| Report a security problem | [SECURITY.md](SECURITY.md) |

---

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui, TanStack Query, next-intl (Bangla/English) |
| Widget | Preact + Shadow DOM (`agent.js`) |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 async, arq, uv |
| Data | PostgreSQL + pgvector + pg_trgm (RLS), Redis, SeaweedFS (S3 API) |
| Voice | LiveKit (WebRTC) + streaming Bangla STT / TTS |
| AI | Hosted LLMs (free tiers) + Ollama on laptops; local ONNX embeddings |
| Observability | Langfuse |
| Deployment | Docker Compose on laptops until `v1.0`, then on a Contabo VPS + Vercel |

---

## Quick start

**First, after cloning (every member, once):**

```bash
bash scripts/setup-git.sh   # commit template + commit-message checker
```

*`make up` works now (F0-2); `make migrate` and `make seed` come with F0-3 and F0-8. Run `make help` to see what exists:*

```bash
cp .env.example .env   # fill in values; never commit .env
make up                # start core services
make migrate
make seed              # demo shop, bank, and Islamic site
```

Dashboard: http://localhost:3000 · API docs: http://localhost:8000/docs

---

## Repository layout

```
frontend/   Next.js app (public site + dashboard)
widget/     Embeddable agent.js
backend/    FastAPI app, workers, voice agent (one Python package)
benchmark/  Bangla benchmark
deploy/     Production Compose, Caddy, LiveKit config
docs/       All documentation (SRS, architecture, ADRs, designs…)
```
