# 09: Build the default map (the person must be present)

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** The tutor teaches the default map anew, with the current rules, on blank documents and clean instances of the programs chosen with the person, acting on the person's real desktop. The content report is generated and shown to the person, who approves it; only then is the approval file written and the map packaged. Lessons taught with the first model are not reused. This ticket cannot run unattended. (Spec stories 1, 55; Further Notes.)

**Blocked by:** 01, 02, 06, 07

**Status:** ready-for-agent

- [ ] A set of generic steps with tags and technologies covers the programs agreed with the person, each taught on a blank document
- [ ] The person has seen the content report and approved it; the approval file matches the packaged map and the check of ticket 07 passes
- [ ] No account name, personal text, file path or secret value is in the map
- [ ] A built wheel starts with the default map on and a flow can be built from it by hand on the first day
- [ ] The steps read as not confirmed on this machine until they have worked once
