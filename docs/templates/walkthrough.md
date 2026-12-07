# F<id>: <Feature name>, Walkthrough

**Version:** 0.1 · **Date:** YYYY-MM-DD · **Owner:** <member> · **Status:** Draft

**Design:** <link to the design doc> · **Level:** Deep | Standard | Light

## Progress

- [ ] Stage 1: Map
- [ ] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

<The problem in two sentences.>

*Figure 1: How data moves through this feature.*

```mermaid
flowchart LR
    A[Input] --> B[This feature] --> C[Result]
```

**Planned files**

```
<path>    <what it does, in one line>
```

**Read first** (up to three)

| Read | Why |
|---|---|
| | |

## 2. The skeleton

**Run it:** <commands and what you should see>

*Figure 2: One request through the real files.*

```mermaid
sequenceDiagram
    participant U as User
    participant A as api
    U->>A: request
    A-->>U: example data
```

**Tour** (in the order the code runs)

1. <file link>: <one sentence>

**Still fake:** <what returns example data, and which task replaces it>

## 3. Build log

### <Task ID>: <name>

- **What changed:**
- **Why this way:**
- **Rejected:**
- **Read this file:**

## 4. Debrief

### What happened

<Diagram of the finished flow, and how it differs from the skeleton.>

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

<One safe 15-minute change, what you should see, and how to undo it.>

### Worth revisiting

- <Topics that needed a second explanation>
