# 01: Layers of knowledge maps in storage

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** What the apprentice knows is read through a stack of knowledge maps. Every map is a database of its own with the step shape of ADR 0007; the default map is a read-only file inside the package (empty for now) and always the lowest layer; user maps are files next to the person's data. A registry in the person's database records each map (identifier, name, origin, enabled, position, whether it is the receiving map). A step on a technology is looked up from the top layer down among enabled maps and the first hit wins; one step name on several technologies is one step with the union of its locators, each from the highest layer that has it. What the tutor teaches is saved in the receiving map; with no receiving map, saving a lesson is refused with a message that says how to create one. On first start with this version the steps and tags of a model v2 database become the first user map, which is receiving, and nothing is lost. A step whose locator comes from the default map or an imported map and has no local success is shown as not confirmed on this machine; it runs as today. A node whose step is not found in any enabled map is refused before anything is touched and the message names the map that holds it when a disabled one does. The existing screens keep working on top of this. (Spec stories 17, 18, 29 to 31, 43, 44, 45, 46, 56.)

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] A flow runs with steps from two maps, and when both maps know the same step on the same technology the higher layer's locator is the one used
- [x] One step name known on two technologies in two different maps is one step with both locators
- [x] Teaching saves into the receiving map and never into the default map; with no receiving map the lesson is refused and nothing is saved
- [x] A model v2 database starts with its steps and tags as the first user map, receiving, and a second start does not repeat it
- [x] A step from the default or an imported map reads as not confirmed until it has worked once on this machine, then not; it runs as steps run today
- [x] A node whose map is off is refused before anything is touched and the message names the step and the map
- [x] Existing screens and tutor tools keep working; the old factory-file parameter is replaced by the layered read and no second reader remains
- [x] Behaviour is proven by engine, API and MCP tests with the stand-in desktop, red before green; existing tests naming the factory file are updated

## Answer

What the apprentice knows is read through a stack of knowledge maps (a registry in the person's database, one file per map, a read-only default map inside the package). The top layer wins, one step name on several technologies is one step with a locator from the highest layer that has it, lessons are saved in the receiving map, and a model v2 database becomes the first user map once. A step from the default or an imported map reads as not confirmed until it works here. Later fixes: a copy keeps its steps not confirmed, shipped steps are not held back by a program version difference, every refusal names the switched-off map.
Commits: 7158a3b, 6901c8b, e45f3c4, 89e4e54, aad9872.
