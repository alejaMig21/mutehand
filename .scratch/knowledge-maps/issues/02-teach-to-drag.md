# 02: The tutor teaches a drag

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** `teach_step` accepts a drag: a source control with a point given as fractions of it, and a destination (the same control or another) with a point given as fractions. The step stores it and the engine's existing drag replays it. No other geometry option is added. (Spec stories 49, 50.)

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] A drag inside one control, from a point to a point given as fractions, is taught and replayed through the stand-in desktop with the same points
- [x] A drag from one control to another is taught and replayed
- [x] A fraction outside 0 to 1 or a missing control is refused before the app is touched, with a plain message
- [x] The naming, tag, consent and action rules of ADR 0007 hold for a drag step
- [x] `docs/agents/tutor.md` and the tool docstring describe it in a few lines
- [x] Behaviour is proven by MCP tests through the in-process client and engine tests, red before green

## Answer

`teach_step` teaches a drag from one point to another (fractions of a control, inside one control or between two) and the engine replays it with the same points; bad fractions are refused before the app is touched. Later: a physical mouse action is refused unless the program is in front.
Commits: cb33600, aad9872.
