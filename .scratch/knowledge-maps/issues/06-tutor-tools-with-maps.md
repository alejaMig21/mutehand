# 06: Tutor tools that work with maps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** `teach_step` saves into the receiving map and keeps its rules; when there is no receiving map the answer says how to create one. The listing tool reads across the enabled maps and returns, for each step, the map it comes from; a private technology's steps are counted and never named. The tutor does not create, delete or switch maps. `docs/agents/tutor.md` is updated for maps. (Spec stories 45 to 48, 51.)

**Blocked by:** 01

**Status:** resolved

- [x] A lesson lands in the receiving map; the answer names it
- [x] With no receiving map the lesson is refused and the answer says how to create one
- [x] The listing shows each step once with all its technologies and the map it comes from, across enabled maps only
- [x] A private technology's steps are counted, with no names, tags or control names
- [x] No tutor tool creates, deletes or switches a map
- [x] The playbook names every tool with its current arguments and the playbook test passes
- [x] Behaviour is proven by MCP tests through the in-process client with the stand-in desktop, red before green

## Answer

The tutor saves into the receiving map (the answer names it), lists steps across enabled maps with the map each locator comes from, counts private technologies, and has no tool to create, delete or switch maps.
Commits: 189a1fb.
