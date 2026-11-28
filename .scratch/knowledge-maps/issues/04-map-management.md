# 04: Manage the stack of maps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** Knowledge shows the list of maps (the default map clearly marked, then the person's) with name, origin, number of steps and whether each is on. A switch turns a map on or off; the default map can be switched but not deleted or made receiving. One user map is marked as the receiving map and the person can change it. Maps can be reordered. The person can create an empty map and copy any map, including the default; a copy becomes the receiving map. (Spec stories 6 to 18, 42.)

**Blocked by:** 01, 03

**Status:** ready-for-agent

- [ ] The list shows each map with its origin, step count and switch, and the receiving marker is on exactly one user map
- [ ] Turning the default map off removes its steps from the node panel and from the Knowledge list; turning it on brings them back
- [ ] A new empty map and a copy of any map, the default included, appear and the copy becomes receiving
- [ ] The default map cannot be deleted or made receiving; the controls say why
- [ ] Reordering changes which map wins when two know the same step on the same technology
- [ ] The node panel finds steps across all enabled maps
- [ ] It fits 683 px and 390 px, works from the keyboard and a screen reader, and keeps its contrast
- [ ] Behaviour is proven by browser tests against the real API with the stand-in desktop and scheduler, red before green
