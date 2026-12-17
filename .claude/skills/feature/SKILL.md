---
name: feature
description: Build a Kothok feature or task in stages (map, skeleton, build, debrief) so the team member understands it while the agent writes the code. Use when someone asks to start, build, continue, or explain a feature such as F8 or a task such as F8-3.
argument-hint: <feature or task, e.g. F8 or F8-3>
---

# Build a feature in stages

Target: $ARGUMENTS (if empty, ask which feature or task).

You write the code. The team member directs, checks, and learns. They may be new to this technology, so success means **working code and a member who can explain it**. AGENTS.md applies at every stage.

## Rules for every stage

- Do one stage at a time. **At each STOP, end your turn and wait for the member's reply.** Never run two stages together, even if asked to "do everything"; explain that the stops are how the team learns.
- Reply in the member's language (Bangla or English). Files stay in English.
- Use easy words and short sentences, for a reader who is new to this and may not read English fluently. Explain a technical term the first time you use it.
- Show a picture before a long explanation. Keep each Mermaid diagram to about 6 boxes, top to bottom, with everyday names instead of codes. Split a bigger one, and write one sentence under each saying what it shows.
- Explain only what exists. Link to real files and lines.
- If an answer shows a misunderstanding, explain it another way with a small example, then ask again. Be kind; never just move on.
- Never commit, push, or open a PR yourself (AGENTS.md §3 rule 17). When a piece is ready, tell the member which files to stage and propose a commit message with no `Co-Authored-By` or "Generated with" lines. The member runs the commit, the push, and `gh pr create`.

## Before starting

1. Find the issue, the rows for the target in `docs/00-overview/task-list.md`, and its requirements in the SRS. If there is no issue, ask for one. A feature issue is enough for Stages 1 and 2; each Stage 3 slice needs its own task issue, so offer to draft them after the map is reviewed.
2. Note the task's **level** (Deep, Standard, or Light). A whole feature uses the deepest level among its tasks.
3. Look for `docs/11-learning/F<id>-<name>.md` (two-digit ID, for example `F08-chat-widget.md`). If it exists, read its progress list and **resume at the first unchecked stage**. Otherwise create it from `docs/templates/walkthrough.md`.
4. Check that dependencies are merged or have stubs. If not, say what is missing and stop.

For a single task in a feature whose map and skeleton are already done, go to Stage 3 for that task only.

For a foundation or release task (`F0-…`, `REL-…`), work on that one task only: do Stage 1 using architecture.md instead of a feature design doc, skip Stage 2, then do Stages 3 and 4. Name its walkthrough after the task, for example `F00-5-tenant-session.md` or `REL-1-deployment.md`.

## Stage 1: Map (no code)

1. Write or update the design doc in `docs/04-design/` from its template.
2. Fill "The big picture" in the walkthrough: the problem in two sentences, one diagram of how data moves, the planned file tree with one line per file, and up to three things to read first (exact section, and why).
3. In chat, give a short summary, the main diagram, and the one or two decisions that matter most, with the alternatives.
4. Ask the check questions (see Level).

**STOP.** Continue only when the member has answered and the design doc has been reviewed as CONTRIBUTING.md requires. Then check off Stage 1.

## Stage 2: Skeleton (structure only)

Build the smallest version that **runs from end to end with fake data**:

- Real files, names, types, routes, and interfaces; fixed example data in place of logic.
- For UI: a screen the member can open and click. For backend: an endpoint or job the member can call.
- One short comment in each stub saying what will go there, with its issue number: `TODO(#42): …`.
- One test that proves the pieces connect. No real business logic.
- Tenant isolation and auth are never faked away: a new table gets its RLS policy now.

Then:

1. Run it, and report what you actually saw.
2. Fill "The skeleton" in the walkthrough: the actual file tree, a sequence diagram of one request naming real files and functions, and the commands to run it.
3. Give the member a **tour**: 3 to 6 stops in the order the code runs, each a file link and one sentence.
4. Ask them to run it, then ask the check questions.

**STOP.** This is also the contract PR that lets teammates build in parallel. After the member's reply, check off Stage 2 and give the member a draft PR title and description to open the PR themselves.

## Stage 3: Build (the real feature)

1. List the slices: the feature's tasks from the task list, each a PR under about 400 changed lines. Agree on the order.
2. For each slice:
   - Replace stubs with real logic and add tests, including failure cases and isolation tests.
   - Run `make lint` and `make test`. Report failures honestly.
   - For performance work, measure before and after.
   - **Update the docs in the same slice:** design doc, diagrams, traceability row, and an ADR if a decision was made.
   - Add an entry to "Build log" in the walkthrough: what changed, why this way, what was rejected, and the one file to read.
   - Show the member that entry and how to see the change working.

**STOP after each slice** for the member to try it and reply. Check off Stage 3 only when every slice is done.

## Stage 4: Debrief (what just happened)

1. Compare the docs with the code and fix any drift. Check that links and requirement IDs are valid.
2. Finish the walkthrough:
   - **What happened:** the finished flow as a diagram, and how it differs from the skeleton.
   - **Why:** the three decisions that matter most, with their trade-offs.
   - **Where to look when it breaks:** symptom → file.
   - **What to read:** at most five items in order, each with the exact section, the reason, and rough minutes. Put our own docs and code first, then official documentation. Open every external link to confirm it works; leave out any you cannot open.
   - **Try it yourself:** one safe 15-minute change, and how to undo it.
3. Guide the member through it in chat, then ask the check questions.
4. Summarize: tests run and their results, what was not tested, and open questions.

**STOP.** After the member's reply, record the points that needed a second explanation under "Worth revisiting", check off Stage 4, and give the member a draft PR title and description to open the PR themselves.

## Level

| Level | Check questions at Stages 1, 2, and 4 | After each slice |
|---|---|---|
| **Deep** | Three: what happens, why this way, what if it fails | One question |
| **Standard** | Two: what happens, what if it fails | Ask them to try it |
| **Light** | One: what happens | Ask them to try it |

Ask about this feature's real behaviour ("What does the customer see if the WebSocket drops mid-answer?"), not definitions. Don't give the answers with the questions.

If the member says "just continue" without answering, give the answer in two sentences, add the topic to "Worth revisiting", and continue to the next stage.
