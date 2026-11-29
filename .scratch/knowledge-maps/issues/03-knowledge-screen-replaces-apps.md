# 03: The Knowledge screen replaces Apps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** The Apps screen, its HTTP endpoints and its tests are replaced by Knowledge. Navigation is Home and Knowledge. Knowledge lists the steps with the single filter of the node panel (one rule for names and tags) and shows which map each step comes from. A step's detail lists its technologies with, for each, its state, the permission with take back and give again, blocked with allow again, the relearn message to send to the tutor, and the private mark. The cards on Home that lead to a step land on its detail; what needs attention stays on Home. (Spec stories 4, 5, 19, 32 to 41, 58, 59, 60.)

**Blocked by:** 01

**Status:** resolved

- [x] Navigation shows Home and Knowledge only; Apps and its endpoints are gone
- [x] Typing "Excel" lists the steps learned for Excel and typing "Save" lists every Save, as in the node panel
- [x] A step detail shows each technology with its state; taking a permission back, giving it again, allowing a blocked step again and marking a technology private work from there
- [x] A private technology's steps show by name and never a control name or anything read from its screen
- [x] A step that must be learned again after an update says so and gives the message to send to the tutor
- [x] The Home cards for permission, blocked and relearn lead to the step's detail
- [x] It fits 683 px and 390 px, works from the keyboard and a screen reader, and keeps its contrast
- [x] Behaviour is proven by browser tests against the real API with the stand-in desktop and scheduler, red before green; the old Apps tests are replaced

## Answer

The Knowledge screen replaces Apps: the step list with the single filter, a detail per technology (state, permission, blocked, relearn, private) and the Home cards that lead to a step.
Commits: 47adb7e, b4e33a2, b8ca37a.
