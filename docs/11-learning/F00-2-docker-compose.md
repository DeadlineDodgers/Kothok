# F0-2: Docker Compose, healthchecks, Makefile, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [architecture.md §11–§12](../02-architecture/architecture.md), [team-plan.md §5](../00-overview/team-plan.md), [ADR-0017](../03-decisions/adr/0017-s3-storage-seaweedfs.md) (a foundation task, so no feature design doc) · **Level:** Standard · **Issue:** #3

**Requirements:** NFR-PO-01 (same Compose file on laptops and server), NFR-R-04 (health checks and automatic restart). Also checks the signed-URL part of NFR-S-07 for ADR-0017.

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton (skipped: foundation task)
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Every member must run the same database, cache, and file storage, with the same versions and settings, with one command. F0-2 puts these services in Docker Compose with health checks, adds short `make` commands, and proves that the file storage gives browser links that work and then expire.

*Figure 1: What `make up` starts in F0-2.*

```mermaid
flowchart TD
    A[make up] --> B[Docker Compose reads the Compose files and .env]
    B --> C[db: PostgreSQL with pgvector and pg_trgm]
    B --> D[redis: cache and job queue]
    B --> E[seaweedfs: file storage with the S3 API]
    C & D & E --> F[Health checks report healthy]
```

Later tasks add their own services to the same file: `api`, `worker`, and `scheduler` (F0-4), `frontend` (F0-6). They will wait until `db` and `redis` are healthy.

*Figure 2: The signed-URL check (`make check-storage`).*

```mermaid
flowchart TD
    A[Make a bucket and upload a test file inside Docker] --> B[Sign a link for localhost:8333, valid a few seconds]
    B --> C[Download it from the laptop: must work]
    C --> D[Wait until it expires, download again: must be refused]
```

**Planned files**

```
docker-compose.yml              base: db, redis, seaweedfs; pinned versions, health checks, restart policy, named volumes
docker-compose.override.yml     laptop only (auto-loaded): ports on 127.0.0.1 so the laptop and browser can reach them
docker/db/init/01-roles.sh      first start only: app role (no BYPASSRLS) and admin role, extensions vector and pg_trgm
scripts/check-storage.sh        the signed-URL check in Figure 2
Makefile                        make help, up, down, ps, logs, check-storage (later tasks add migrate, seed, test, lint)
.env.example                    any new variable, with a comment
docs/11-learning/F00-2-docker-compose.md   this walkthrough
docs/traceability.md            rows NFR-PO-01, NFR-R-04
docs/03-decisions/adr/0017-…    record the result of the signed-URL check
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [team-plan.md §5 Docker Setup](../00-overview/team-plan.md) | The files, profiles, `make` commands, and rules we agreed on |
| [architecture.md §11.3 and §12](../02-architecture/architecture.md) | Which services exist, their memory limits, and where files live |
| [ADR-0017](../03-decisions/adr/0017-s3-storage-seaweedfs.md) | Why SeaweedFS, and why F0-2 must check signed URLs first |

## 2. The skeleton

Skipped: F0-2 is a foundation task (see the `feature` skill).

## 3. Build log

### F0-2: Docker Compose, healthchecks, Makefile

- **What changed:**
  - [docker-compose.yml](../../docker-compose.yml): `db` (PostgreSQL 17 + pgvector 0.8.7), `redis` (8.12.2, saves to disk), `seaweedfs` (4.58, S3 API on port 8333). Pinned versions, health checks, `restart: unless-stopped`, named volumes. A `storage-check` tool container (AWS CLI 2.44.2) runs only in the `tools` profile.
  - [docker-compose.override.yml](../../docker-compose.override.yml): ports 5432, 6379, 8333 on `127.0.0.1` only.
  - [docker/db/init/01-roles.sh](../../docker/db/init/01-roles.sh): extensions `vector` and `pg_trgm`; role `app` (not superuser, no `BYPASSRLS`, data access only); `admin` is the Postgres superuser from `POSTGRES_USER`.
  - [scripts/check-storage.sh](../../scripts/check-storage.sh) and [Makefile](../../Makefile): `make help / up / down / down-volumes / ps / logs / check-storage`. `make up` creates `.env` from `.env.example` if it is missing.
  - [.env.example](../../.env.example): `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DB_APP_PASSWORD`.
- **Why this way:**
  - Only the data services now: everything in this PR really runs. F0-4 adds `api`, `worker`, `scheduler`; F0-6 adds `frontend`.
  - Roles in an init script, not a migration: Alembic logs in as `admin`, so `admin` and `app` must exist first, and extensions need a superuser.
  - The db health check uses `-h 127.0.0.1`: on the first start, Postgres runs a temporary socket-only server for the init script; checking over TCP keeps the db "unhealthy" until init is finished, so no service connects too early.
  - SeaweedFS writes its S3 key file from `.env` at start, so no key is stored in Git (NFR-PO-02).
- **Rejected:** placeholder containers for `api` and `frontend` (fake, replaced later anyway); a Python script for the storage check (no Python project until F0-4); publishing ports on all network interfaces (others on the same Wi-Fi could reach the database).
- **Tested (2026-12-17):**
  - `make up` from empty: all three healthy in about 6 seconds.
  - `app` role: `rolsuper = f`, `rolbypassrls = f`; `CREATE TABLE` as `app` is refused.
  - `make check-storage`: signed link works; unsigned and expired links get 403.
  - NFR-R-04: `redis-cli shutdown` → Docker restarted Redis (1 restart, healthy).
  - A Redis key and the `app` role survive `make down` + `make up`.
- **Read this file:** [docker-compose.yml](../../docker-compose.yml): every service follows the same pattern (pinned image, restart, volume, health check), and F0-4 and F0-6 copy it.

## 4. Debrief

### What happened

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| | | |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| | |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | | | |

### Try it yourself

### Worth revisiting

- Published ports: containers reach each other by service name (`seaweedfs:8333`), but the laptop and browser reach a container only through a port published in `docker-compose.override.yml` (`localhost:8333`). "Connection refused" on `localhost` → check the `ports:` lines and the PORTS column of `make ps`.
- Health checks: without them, `api` would start before Postgres is ready and crash with "connection refused"; with them, it waits for `service_healthy`.
