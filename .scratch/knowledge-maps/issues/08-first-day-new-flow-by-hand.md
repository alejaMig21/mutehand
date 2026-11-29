# 08: The first day offers New flow when a map has steps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** On the first day, Home shows a "New flow" button when any enabled map holds at least one step; otherwise it keeps the existing message that says how to start a lesson in the chat. (Spec stories 1 to 3.)

**Blocked by:** 01

**Status:** resolved

- [x] With an enabled map that holds a step, the first day shows "New flow" and it opens the flow screen
- [x] With every map off or empty, the first day shows the message for the chat and no "New flow"
- [x] Turning a map on or off changes the first day without a reload of the whole app
- [x] It fits 683 px and 390 px and works from the keyboard
- [x] Behaviour is proven by browser tests against the real API with the stand-in desktop and scheduler, red before green

## Answer

The first day shows New flow when any enabled map holds a step and keeps the chat message otherwise; the behaviour already existed, so the ticket added the tests and a harness dataset.
Commits: c500283.
