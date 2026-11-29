# 10: Acceptance with non-technical personas on Knowledge and maps

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** The casual, child and elephant personas use Knowledge, the maps and the first day on first-day, everyday and many-apps data, seeing only pictures and given no vocabulary; the harness datasets are rebuilt for maps and the README is updated. What they cannot do is fixed and replayed. Scores are compared with the last round in `.scratch/mutehand-v2/acceptance.md`.

**Blocked by:** 01, 02, 03, 04, 05, 06, 07, 08, 09

**Status:** resolved

- [x] Each persona reports scores, tries finished and troubles with pictures on the three datasets
- [x] Every defect found is fixed with a test and rerun for the persona that found it
- [x] The harness datasets include a default map, a user map and an imported map, and the README describes maps
- [x] The report is written next to the spec and compares with the previous round

## Answer

Casual, child and elephant ran on first-day, first-day-real, everyday and many-apps; ten defects were fixed with tests and the rest were decisions kept. The report is `../acceptance.md`.
Commits: 893b1d5 (harness), e1cc4d1 (report), 46c6e35, 7c92233, 4efba2d, 65f0e43 (fixes).
