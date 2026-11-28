# 06: Tutor tools that work with maps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** `teach_step` saves into the receiving map and keeps its rules; when there is no receiving map the answer says how to create one. The listing tool reads across the enabled maps and returns, for each step, the map it comes from; a private technology's steps are counted and never named. The tutor does not create, delete or switch maps. `docs/agents/tutor.md` is updated for maps. (Spec stories 45 to 48, 51.)

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] A lesson lands in the receiving map; the answer names it
- [ ] With no receiving map the lesson is refused and the answer says how to create one
- [ ] The listing shows each step once with all its technologies and the map it comes from, across enabled maps only
- [ ] A private technology's steps are counted, with no names, tags or control names
- [ ] No tutor tool creates, deletes or switches a map
- [ ] The playbook names every tool with its current arguments and the playbook test passes
- [ ] Behaviour is proven by MCP tests through the in-process client with the stand-in desktop, red before green
