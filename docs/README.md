# Documentation Map

All design and analysis for the project lives here, reviewed in PRs like code. How to write docs: [CONVENTIONS.md](CONVENTIONS.md).

| Folder | Contains | Owner | Status |
|---|---|---|---|
| [00-overview/](00-overview/) | [blueprint.md](00-overview/blueprint.md) (product vision, v3.1), [feature-plan.md](00-overview/feature-plan.md), [team-plan.md](00-overview/team-plan.md), [team-lead-guide.md](00-overview/team-lead-guide.md) (how to run the team), [task-list.md](00-overview/task-list.md) (all tasks in order), [glossary.md](00-overview/glossary.md) | All | ✅ |
| [01-requirements/](01-requirements/) | [srs.md](01-requirements/srs.md) (**IEEE-style SRS**, all requirement IDs, use cases, ERD, DFD, state diagrams) | Architecture steward | 🟡 v0.12 in review |
| [02-architecture/](02-architecture/) | [architecture.md](02-architecture/architecture.md), C4 diagrams, deployment | Architecture steward | 🟡 architecture v1.3 in review · ⬜ C4 |
| [03-decisions/](03-decisions/) | ADRs (one per decision) + [index](03-decisions/README.md) | All | 🟡 26 proposed, team review pending |
| [04-design/](04-design/) | One design doc per feature: `F<id>-<name>.md` | Feature owner | ⬜ written before each feature |
| [05-data/](05-data/) | ERD, data dictionary, RLS rules | A | ⬜ |
| [06-api/](06-api/) | API guidelines (OpenAPI itself is generated) | B | ⬜ |
| [07-flows/](07-flows/) | Sequence diagrams, state diagrams | Feature owner | ⬜ |
| [08-security/](08-security/) | Threat model (STRIDE) | B | ⬜ |
| [09-quality/](09-quality/) | NFR measurements, test strategy, Bangla benchmark | C | ⬜ |
| [10-operations/](10-operations/) | Deployment after `v1.0` (Contabo + Vercel), backup/restore, runbooks | A | ⬜ |
| [11-learning/](11-learning/) | One walkthrough per feature: diagrams, code tour, reasons, reading list | Feature owner | ⬜ written while building |
| [risk-register.md](risk-register.md) | Living list of risks | Architecture steward | ✅ seeded |
| [traceability.md](traceability.md) | Requirement → feature → design → code → test | Architecture steward | 🟡 all rows planned |
| [templates/](templates/) | ADR, design doc, use case, walkthrough templates | — | ✅ |

✅ done · 🟡 started · ⬜ not started

## Source of truth order

Accepted **ADRs** → **SRS** → **architecture.md** → **feature design docs** → code → **blueprint** (vision) → **feature plan**.

For work rather than design: **CONTRIBUTING.md** and **AGENTS.md** set the rules, the **task list** sets tasks, owners, and dates, and the **team plan** and **team lead guide** explain them.

Until the team accepts the ADRs, the SRS is the highest document. The proposed ADRs explain its reasons.

If two documents disagree, fix the lower one (or write a new ADR) in a PR. Never leave the conflict.
