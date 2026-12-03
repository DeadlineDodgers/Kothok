# Documentation Map

All design and analysis for the project lives here, reviewed in PRs like code. How to write docs: [CONVENTIONS.md](CONVENTIONS.md).

| Folder | Contains | Owner | Status |
|---|---|---|---|
| [00-overview/](00-overview/) | [blueprint.md](00-overview/blueprint.md) (product vision, v3.0), [feature-plan.md](00-overview/feature-plan.md), [team-plan.md](00-overview/team-plan.md), [glossary.md](00-overview/glossary.md) | All | ✅ |
| [01-requirements/](01-requirements/) | [srs.md](01-requirements/srs.md) (**IEEE-style SRS**, all requirement IDs, use cases, ERD, DFD, state diagrams) | Architecture steward | 🟡 v0.9 in review |
| [02-architecture/](02-architecture/) | [architecture.md](02-architecture/architecture.md), C4 diagrams, deployment | Architecture steward | ✅ architecture · 🟡 C4 |
| [03-decisions/](03-decisions/) | ADRs (one per decision) + [index](03-decisions/README.md) | All | 🟡 25 proposed, team review pending |
| [04-design/](04-design/) | One design doc per feature: `F<id>-<name>.md` | Feature owner | ⬜ written before each feature |
| [05-data/](05-data/) | ERD, data dictionary, RLS rules | A | ⬜ |
| [06-api/](06-api/) | API guidelines (OpenAPI itself is generated) | B | ⬜ |
| [07-flows/](07-flows/) | Sequence diagrams, state diagrams | Feature owner | ⬜ |
| [08-security/](08-security/) | Threat model (STRIDE) | B | ⬜ |
| [09-quality/](09-quality/) | NFR measurements, test strategy, Bangla benchmark | C | ⬜ |
| [10-operations/](10-operations/) | Deployment (Oracle + Vercel), backup/restore, runbooks | A | ⬜ |
| [risk-register.md](risk-register.md) | Living list of risks | Architecture steward | ✅ seeded |
| [traceability.md](traceability.md) | Requirement → feature → design → code → test | Architecture steward | 🟡 all rows planned |
| [templates/](templates/) | ADR, design doc, use case templates | — | ✅ |

✅ done · 🟡 started · ⬜ not started

## Source of truth order

Accepted **ADRs** → **SRS** → **architecture.md** → **feature design docs** → code.
If two documents disagree, fix the lower one (or write a new ADR) in a PR. Never leave the conflict.
