# 05 — Notifications

**Goal:** Nobody has to look at the screen to learn that something is wrong.

**To do**
- `Notifier` interface in connectors/base.py; SMTP client and a simulator that keeps messages; the simulator is the default, a real server is an owner setting.
- Events: forecast ready, forecast fell back, readings late, job failed, deadline near without an approved offer; each once per day and subject; per user on or off.
- Messages in the user's language, without values that are confidential; list in the top bar.

**Done when:** check clean; tests for once-only and language; pushed.

**Out of scope:** SMS, messengers. Which mail server is used is the owner's decision.
