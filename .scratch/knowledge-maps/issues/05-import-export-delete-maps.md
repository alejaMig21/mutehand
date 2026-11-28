# 05: Import, export and delete maps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** A map can be imported from a file (always a new map, never merged), refused with a plain reason when the file is not a map, is too large or is damaged. A map can be exported to one portable file holding the map's name and its steps with tags and locators, never flows, consents, history or secrets (a secret reference travels as a reference). A user or imported map can be deleted; the delete can be undone for a while, also after a reload, and the person is offered an export first. Imported steps are not confirmed on this machine. (Spec stories 20 to 28.)

**Blocked by:** 04

**Status:** ready-for-agent

- [ ] Exporting then importing a map gives a new map with the same steps, tags and locators, and the original is unchanged
- [ ] An exported file holds no flow, consent, history or secret value
- [ ] A file that is not a map, is too large or is damaged is refused with a plain reason and nothing is created
- [ ] Importing never changes an existing map
- [ ] Deleting a map offers an export, can be undone, and the undo survives a reload
- [ ] Imported steps read as not confirmed on this machine
- [ ] Behaviour is proven by API and browser tests with the stand-in desktop and scheduler, red before green
