# 07: Content report and approval of the default map

Spec: `../spec.md`. ADR: `docs/adr/0008-knowledge-maps-in-layers.md`.

**What to build:** A tool lists everything a map contains: programs and versions, step names and tags, sizes of template images, counts of secret references and any stored text field. The default map ships with an approval file that holds the fingerprint of the approved report. A check fails when the shipped map's report differs from the approved one or when the map holds a secret reference or an unapproved text field. The package carries the default map and the app starts with it on. (Spec stories 52 to 54, 57.)

**Blocked by:** 01

**Status:** resolved

- [x] The report lists programs, versions, step names, tags, image sizes, secret-reference count and text fields for any map
- [x] The check passes for an approved default map and fails when a step is added, a tag changes, or a secret reference appears, without a new approval
- [x] A built wheel carries the default map, passes the check and starts with the default map on
- [x] The report never contains anything read from a private technology's screen
- [x] Behaviour is proven by tests of the report and the check, and a wheel smoke check like the one used for the editor, red before green

## Answer

`describe_map` and a content report list everything a map holds; the default map ships with an approval file whose fingerprint covers every table of the file, and a check fails on any change, a secret reference or an unapproved text field; the wheel carries the default map.
Commits: 83c18c3, 4082167, 192de0c, 76f9d6f.
