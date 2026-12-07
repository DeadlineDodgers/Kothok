# Team Lead Guide

**Version:** 2.2 · **Date:** 2026-12-07 · **Owner:** Md Hasan Jamil · **Status:** Draft

A short guide to running the team. All the tasks are in the [task list](task-list.md).

## 1. The main idea

The agent writes the code. Your teammate directs it and learns from it. Every feature is built in four steps:

```mermaid
flowchart TD
    A[Plan] --> B[Simple version] --> C[Real feature] --> D[Explanation]
```

| Step | What the agent does | What your teammate does |
|---|---|---|
| **1. Plan** | Draws how it will work. Writes no code | Reads it and asks questions |
| **2. Simple version** | Makes something that opens and runs, with fake data | Clicks around and sees the parts |
| **3. Real feature** | Builds it piece by piece and updates the docs | Tries each piece |
| **4. Explanation** | Explains what happened, why, and what to read | Reads it and explains it back |

The agent **stops after each step** and waits for your teammate. In the real feature step, it also stops after each piece.

## 2. Who builds what

| Person | Job in simple words | Features |
|---|---|---|
| **Jamil** (you) | Bring in the business's information, pass customers to staff, run the server | F2 Sources, F3 Facts, F10 Handoff, F12 Change detection |
| **Samidul** | Let people sign in, and let customers talk to the agent | F1 Sign-in, F4 Answers, F8 Chat widget, F9 Voice |
| **Rahatul** | Set up the agent, test that it answers correctly, and build the chat box | F5 Agent settings, F6 Tests, F7 Score, F11 Bangla benchmark, and the chat box part of F8 (F8-3) |

## 3. What to build first

```mermaid
flowchart TD
    A["Days 1-3: Make the project run"] --> B["Days 4-7: Sign in and upload documents"]
    B --> C["Days 8-14: Answer questions and test the answers"]
    C --> D["Days 15-21: Chat widget, voice, and demo"]
```

Don't start the next box until the current one works. The [task list](task-list.md) has the exact tasks for each.

**Two things block everyone:** the foundation (Days 1–3) and the answers feature (F4). If either is late, help there first.

## 4. How to give someone a task

1. Open the [task list](task-list.md) and choose the next feature.
2. Check that the tasks it needs are finished.
3. Create a GitHub issue. Copy the example below.
4. Give it to **one** person.
5. Tell them to open Claude Code in the `kothok` folder and type the command.

**Example issue:**

```markdown
Title: [F8] Chat widget
Owner: Samidul
Level: Deep
Reviewer: Rahatul

What we want:
A shop owner adds one line to their website, and customers can chat with our agent.

It is finished when:
- [ ] The chat works on a test website
- [ ] Replies appear little by little, not all at once
- [ ] Websites that are not allowed cannot use it
- [ ] The widget is at most 50 KB (gzipped, before voice)
- [ ] Samidul can explain how it works

Requirements: FR-8.01 to FR-8.07, UI-04, NFR-P-08
Tasks: F8-1, F8-2 (Samidul), F8-3 (Rahatul, with its own issue)
Needs first: F4-3 and F7-3, or their fake versions

Start with: /feature F8
```

**Which level?** The task list already has one for each task. For a whole feature, use the deepest level among its tasks.

| Level | Use it when | Questions the agent asks at each main stop |
|---|---|---|
| **Deep** | Everyone should understand this | 3 |
| **Standard** | A mistake could be serious | 2 |
| **Light** | It is simple, repeated work | 1 |

After you approve the plan, your teammate creates one small issue for each task. The agent can write these for them.

**Don't overload anyone.** Each person should have one main task, plus one Light task at most.

## 5. Example: Samidul builds the chat widget

1. Samidul types `/feature F8`.
2. **Plan:** the agent draws how a message goes from the shop's website to our system and back. The team checks the plan.
3. **Simple version:** a chat button appears on a test page. Every message gets the same fake reply. Now Samidul can see all the parts.
4. **Real feature:** the agent replaces the fake parts with real ones, one by one. Samidul tries each one, and Rahatul reviews it. Rahatul builds the chat box itself (F8-3), and Jamil reviews that.
5. **Explanation:** the agent explains what it built and why, and gives a short reading list. Then Samidul teaches you and Rahatul.

The explanation is saved in `docs/11-learning/`, so anyone can read it later. If Samidul closes the session, typing `/feature F8` again continues the work.

**Good things to ask the agent:**

- "Explain this in easier words."
- "Explain in Bangla."
- "Which file runs first?"
- "What breaks if we remove this?"

**Using another AI tool?** Type this instead:

```text
Read AGENTS.md and .claude/skills/feature/SKILL.md. Follow that workflow for F8. Stop at every STOP.
```

## 6. What you check

Ask one question after each step:

| After | Ask yourself | If the answer is no |
|---|---|---|
| **Plan** | Is this what we want to build? | Change the plan. Nothing is built yet |
| **Simple version** | Does it open, and are the parts clear? | Fix the parts before adding real work |
| **Each real piece** | Does it work, and do the tests pass? | Fix it before starting the next piece |
| **Explanation** | Can my teammate explain it without the agent? | Go through the explanation again |

**People must do these, not agents:**

- create accounts and keep passwords and keys safe
- check that the Bangla is correct and natural
- make the big decisions
- approve and merge the work

## 7. Your routine

**Every day (about 25 minutes)**
- Ask each person: What did you finish? What are you doing now? Are you stuck?
- Check if any work has waited more than one day for review.
- Help people who are stuck before doing your own work.

**Monday, Wednesday, Friday**
- Run the whole project together and write down any bugs.

**Friday**
- Show what works and make a release.
- Ask: What should we keep doing? What should we stop?

**Before Monday**
- Write next week's issues.

**Who reviews whose work?**

| Week | Jamil's work | Samidul's work | Rahatul's work |
|---|---|---|---|
| 1 and 3 | Samidul | Rahatul | Jamil |
| 2 | Rahatul | Jamil | Samidul |

## 8. When there is a problem

| Problem | What to do |
|---|---|
| Someone doesn't understand | Ask the agent for easier words. Still stuck after 30 minutes? Ask a teammate |
| Someone is waiting for another person's work | Use the fake version (stub) for now |
| Someone is slow | Sit with them. Don't finish it for them, or they won't learn |
| You have too much work | Give F10-3 (dashboard) to whoever finishes first |
| The team is late on Day 7 or Day 14 | Cut something, in the order below |

**Cut in this order:**

1. Dashboard charts (part of F10-3)
2. Automatic retesting (part of F12-2); press the button by hand instead. The old version must still stay live until the new one passes
3. The reranker, an extra step that improves search (F4-6)
4. Voice (F9); show a small demo or leave it out

Decide together, and write the change in the SRS.

**Never cut these:** keeping each business's data separate, saying "I'm not sure" instead of guessing, testing the agent's answers, and our own code tests.

## 9. Your first three days

**Day 1**
- [ ] Meet for 45 minutes. Read sections 1, 4 and 5 of this guide together.
- [ ] Choose a start date and a daily meeting time.
- [ ] Check that the GitHub usernames in `.github/CODEOWNERS` are correct.
- [ ] Check that GitHub lets you protect branches. A private repository needs GitHub Pro, which is free for students.
- [ ] Read the proposed decisions (ADRs) and accept or change them. Talk most about 0005, 0007, 0017, 0022 and 0026, which changed on 2026-12-07.
- [ ] Do task F0-1 (Git setup) while the others watch. Then each person makes one small practice change.
- [ ] Check that everyone can use `/feature`.
- [ ] Create the issues for the foundation tasks, and start the Oracle sign-up.

**Day 2**
- [ ] Finish F0-2 (Docker) early. The others need it.
- [ ] Teach the short Git session.
- [ ] Work through F0-3 to F0-9, and start F0-11 (the server).

**Day 3**
- [ ] Build F0-10 together: type a message and see a fake reply.
- [ ] Check that it works on all three laptops. If not, fix this first.
- [ ] Create the Week 1 issues. Each person starts the plan for their first feature.

## 10. Simple word list

| Word | Meaning |
|---|---|
| **Issue** | A task written on GitHub |
| **Branch** | Your own copy of the code, where you can work safely |
| **PR** (pull request) | Asking the team to check your work and add it |
| **Merge** | Adding your work to the team's code |
| **Review** | Checking a teammate's work before it is merged |
| **CI** | Automatic checks that GitHub runs on every PR |
| **Stub** | A fake part that we replace later |
| **Widget** | The small chat box on a customer's website |
| **Walkthrough** | The saved explanation of a feature |
| **ADR** | A short note about a decision and the reason for it |
| **SRS** | The list of everything the system must do |

More words are in the [glossary](glossary.md).

## 11. Feature tree: who gets which feature

Read it from left to right. Each color is one person. Give out each person's features **from top to bottom**.

```mermaid
flowchart LR
    ALL["Everyone together<br/>F0 Foundation<br/>Days 1-3"]
    ALL --> J["JAMIL<br/>Information"]
    ALL --> S["SAMIDUL<br/>Talking to customers"]
    ALL --> R["RAHATUL<br/>Agent and testing"]

    J --> F2["F2 Sources<br/>Week 1"]
    J --> F3["F3 Facts<br/>Week 2"]
    J --> F10["F10 Handoff and dashboard<br/>Week 3"]
    J --> F12["F12 Change detection<br/>Week 3"]

    S --> F1["F1 Sign-in<br/>Week 1"]
    S --> F4["F4 Answers<br/>Weeks 1-2"]
    S --> F8["F8 Chat widget<br/>Week 3"]
    S --> F9["F9 Voice<br/>Week 3"]

    R --> F11["F11 Bangla benchmark<br/>Week 1"]
    R --> F5["F5 Agent settings<br/>Week 1"]
    R --> F6["F6 Tests<br/>Week 2"]
    R --> F7["F7 Score and report<br/>Weeks 2-3"]
    R --> F83["F8-3 Chat box<br/>Week 3"]

    classDef all fill:#eeeeee,stroke:#555555,color:#111111
    classDef jamil fill:#d6e8ff,stroke:#1f5fa8,color:#111111
    classDef samidul fill:#d9f2dc,stroke:#2b7a3a,color:#111111
    classDef rahatul fill:#ffe6c7,stroke:#b5651d,color:#111111
    class ALL all
    class J,F2,F3,F10,F12 jamil
    class S,F1,F4,F8,F9 samidul
    class R,F11,F5,F6,F7,F83 rahatul
```

The same plan as a table:

| When | Give to Jamil | Give to Samidul | Give to Rahatul |
|---|---|---|---|
| **Days 1–3** | F0 Foundation | F0 Foundation | F0 Foundation |
| **Week 1** (Days 4–7) | F2 Sources | F1 Sign-in, then start F4 Answers | F11 Bangla benchmark, then F5 Agent settings |
| **Week 2** (Days 8–14) | F3 Facts | Finish F4 Answers | Connect the AI providers (F11-4), F6 Tests, then start F7 Score |
| **Week 3** (Days 15–21) | F10 Handoff, then F12 Change detection | F8 Chat widget (server side), then F9 Voice | F7-3 Score, then F8-3 Chat box, then finish F7 |

For the small tasks inside each feature, open the [task list](task-list.md).
