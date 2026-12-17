<!-- Title must be a Conventional Commit line, e.g. feat(sources): parse Bangla PDFs -->

## What and why

<!-- What does this PR change, and why? One short paragraph. -->

Closes #

## Feature and requirements

- Feature: F<!-- id --> – <!-- name -->
- Requirements: <!-- FR-x.xx, NFR-x-xx -->
- Design doc: <!-- docs/04-design/F<id>-<name>.md -->

## How to test

1. `make reset-db && make up`
2. <!-- steps a reviewer can follow -->

**Not tested / known gaps:** <!-- be honest; "none" if none -->

## Screenshots / recordings

<!-- Required for UI changes (show Bangla and English if text changed). Delete if not UI. -->

## Checklist

- [ ] Rebased on latest `dev`; `make lint` and `make test` pass
- [ ] Tests added/updated for every behaviour change
- [ ] Touches business data → `workspace_id` + RLS policy + isolation test
- [ ] DB changed → one migration, only one Alembic head
- [ ] API changed → frontend client regenerated (`make api-client`)
- [ ] Docs updated in this PR (design doc, diagrams, ERD, traceability, ADR if a decision was made)
- [ ] New UI text has `bn` and `en` translations
- [ ] Hot path touched (answer engine, chat WS, voice) → latency checked in Langfuse
- [ ] No secrets, `.env`, real customer data, or large binaries
- [ ] AI assistant used → I have read and understand every line
- [ ] I made the commits myself; no `Co-Authored-By` AI lines or "Generated with …" lines in commits or this PR
