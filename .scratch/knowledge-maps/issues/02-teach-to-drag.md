# 02: The tutor teaches a drag

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** `teach_step` accepts a drag: a source control with a point given as fractions of it, and a destination (the same control or another) with a point given as fractions. The step stores it and the engine's existing drag replays it. No other geometry option is added. (Spec stories 49, 50.)

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] A drag inside one control, from a point to a point given as fractions, is taught and replayed through the stand-in desktop with the same points
- [ ] A drag from one control to another is taught and replayed
- [ ] A fraction outside 0 to 1 or a missing control is refused before the app is touched, with a plain message
- [ ] The naming, tag, consent and action rules of ADR 0007 hold for a drag step
- [ ] `docs/agents/tutor.md` and the tool docstring describe it in a few lines
- [ ] Behaviour is proven by MCP tests through the in-process client and engine tests, red before green
