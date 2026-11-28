# Knowledge maps: what the apprentice knows, in layers, with a default that ships

Status: ready-for-agent

Vocabulary is in `GLOSSARY.md` (Knowledge map, Default map, User map, Receiving map, Not confirmed on this machine, Step, Technology, Tag,
Locator, Flow, Node). Binding decisions: ADR 0008 (this spec), ADR 0007 (generic steps, tags, a technology per node), ADR 0003 (the
factory and user layers this generalizes), ADR 0002 (consent), ADR 0004 (no absolute coordinates), ADR 0006 (the editor never starts a
lesson). Phases 2 to 4 of ADR 0007 and ticket 11 of the model v2 spec are separate.

## Problem Statement

A person who installs the app has nothing to build a flow from: a node needs a step, and steps only exist after the tutor has taught
them in a chat. Three non-technical testers stopped on the first day for that reason. What the apprentice knows is also hard to see and
hard to move: the screen that lists it is organised by program ("Apps"), there is no way to start from someone else's knowledge, keep
two sets apart, back one up, or begin again without losing everything. The person sees Mutehand as a platform for automating behaviors,
some tied to a program, and finds a screen of apps the wrong picture.

## Solution

What the apprentice has learned is held in knowledge maps that stack as layers. A default map ships with the app, read-only and always
the lowest layer; the person's own maps sit above it. Each map can be switched on or off, and one user map receives what the tutor
teaches. A person can start an empty map, copy another, import a file as a new map, export a map, and delete a map with the chance to
undo. Steps from the default map and from imports are marked as not confirmed on this machine until they have worked once here. The
Apps screen becomes Knowledge: the list of maps and the list of steps, with the single filter of the node panel, and each step's detail
shows, technology by technology, its state, permission, whether it is blocked, whether it must be learned again and whether the
technology is private. When any enabled map holds a step, "New flow" is available on the first day. The default map is built by
teaching it again with the current rules, on blank documents, and ships only after the person approves a list of everything it contains.

## User Stories

1. As a new person, I want the default map on from the first start, so that I have steps to build a flow with before any lesson.
2. As a new person on the first day, I want a "New flow" button when any enabled map holds a step, so that I can see and use the editor at once.
3. As a new person on the first day with every map off or empty, I want the message that says how to start a lesson in the chat, so that I am never left without a next move.
4. As a person, I want a Knowledge screen instead of Apps, so that the screen shows what the apprentice can do and not only which programs exist.
5. As a person, I want Home and Knowledge as the only two screens in the navigation, so that there is one place for flows and one for knowledge.
6. As a person, I want the list of my maps on Knowledge with the default map first or clearly marked, so that I see what is stacked and in which order.
7. As a person, I want each map to show its name, its origin (default, mine, imported), how many steps it holds and whether it is on, so that I can tell them apart.
8. As a person, I want a switch on each map, so that I can turn the default or an imported map off without deleting it.
9. As a person, I want the default map to be switchable but not deletable, so that I cannot lose the knowledge that ships with the app.
10. As a person, I want one map marked as the one where new lessons are saved, so that I know where what I teach goes.
11. As a person, I want to change which user map receives lessons, so that I can keep a project's knowledge apart.
12. As a person, I want the receiving map to be one of my own maps and never the default, so that the default stays as shipped.
13. As a person, I want to create an empty map, so that I can start knowledge from nothing.
14. As a person, I want to copy any map, including the default, so that I can start from it and change it freely.
15. As a person, I want a copy to become my receiving map, so that I can keep teaching into it at once.
16. As a person, I want to expand a map by having lessons saved into it, so that its knowledge grows with use.
17. As a person, I want what I teach to take precedence over the default when both know the same step on the same technology, so that my version wins.
18. As a person, I want the order of my maps to decide which one wins when two enabled maps know the same step on the same technology, so that the result is predictable.
19. As a person, I want to see which map a step comes from, so that I know where to change or remove it.
20. As a person, I want to import a map from a file, so that I can use knowledge someone gave me.
21. As a person, I want an import to create a new map and never merge into an existing one, so that nothing I have is overwritten.
22. As a person, I want an import to be refused with a plain reason when the file is not a map, is too large or is damaged, so that a bad file does nothing.
23. As a person, I want to export a map to a file, so that I can back it up or share it.
24. As a person, I want an exported file to hold only what the map holds, never my flows, consents, history or secrets, so that sharing it is safe.
25. As a person, I want to delete one of my maps, so that I can clean up.
26. As a person, I want a deleted map to be undoable for a while, so that a slip is not final.
27. As a person, I want to be offered an export before a map is deleted, so that I can keep a copy.
28. As a person, I want a deleted map's undo to survive a reload, so that closing the page does not take it away.
29. As a person, I want steps from the default map and from imports marked "not confirmed on this machine", so that I know they have not worked here yet.
30. As a person, I want that mark to clear once the step has worked here, so that it reflects what happened on my machine.
31. As a person, I want a flow that uses a not-confirmed step to run as it does today, and I want its state shown, so that nothing is blocked without a reason.
32. As a person, I want to list the steps with one filter that matches names and tags, so that I find "Save" or everything for "Excel" the same way as in the node panel.
33. As a person, I want to open a step and see it technology by technology, so that I can tell how it is learned in each program.
34. As a person, I want each technology of a step to show its state (trusted, suspect, to be learned again, blocked), so that I know whether it can be relied on.
35. As a person, I want to take back a permission and give it again from that detail, so that consent is managed where the step is.
36. As a person, I want to allow again a blocked step from that detail, so that I can undo a block.
37. As a person, I want a step that must be learned again after a program update to say so there and to give me the message to send to the tutor, so that I know what to do.
38. As a person, I want to mark a technology as private from that detail, so that nothing read from it is shown or sent.
39. As a person, I want a private technology's steps to show by name but never a control name or anything read from its screen, so that the privacy rule keeps holding.
40. As a person, I want what needs attention to stay on Home, so that I see it without opening Knowledge.
41. As a person, I want the permission and blocked cards on Home to lead to the step's detail, so that I land where I can act.
42. As a person with a flow open, I want the node panel to find steps across all enabled maps, so that the maps I use are the ones I can build from.
43. As a person, I want a step turned off with its map to disappear from the node panel but stay in the flows that use it, with a clear "not learned" state, so that a flow is never changed behind my back.
44. As a person running a flow, I want a node whose step is in a map that is now off to be refused before anything is touched, with a message that names the step and says which map holds it, so that I can switch it on.
45. As a tutor, I want what I teach saved into the receiving map, so that the person's own map grows and the default stays as shipped.
46. As a tutor, I want to be told when there is no receiving map, with the way to create one, so that a lesson never fails silently.
47. As a tutor, I want to list known steps across the enabled maps and see which map each comes from, so that I do not teach what already exists.
48. As a tutor, I want a private technology's steps counted and never named in my listing, so that the privacy rule keeps holding.
49. As a tutor, I want to teach a drag from one point to another, each point given as fractions of a control, so that drawing and moving things can be taught.
50. As a tutor, I want a drag between two different controls to be teachable too, so that dragging an item onto a target works.
51. As a tutor, I want the existing naming, tag and action rules to hold in whichever map receives the lesson, so that maps stay consistent.
52. As the maintainer, I want a list of everything a map contains (programs, versions, step names, sizes of template images, references to secrets, any stored text), so that I can approve what ships.
53. As the maintainer, I want the default map to fail the build when it holds a secret reference or text that was not approved, so that nothing personal can ship by accident.
54. As the maintainer, I want the approved list tied to the content of the shipped map, so that changing the map without a new approval is caught.
55. As the maintainer, I want the default map built by teaching again with the current rules on blank documents, so that it uses the names and structure of the model.
56. As a person who upgrades from the model v2 database, I want my existing steps to become my first map and to receive lessons, so that nothing I taught is lost.
57. As a person, I want the app package to carry the default map and start with it on, so that an installed copy behaves like a development copy.
58. As a person using a narrow window, I want the Knowledge screen to fit and stay readable, so that nothing depends on a wide screen.
59. As a person using the keyboard or a screen reader, I want the switches, the filter and the details to be operable and named, so that the screen is not only visual.
60. As a person, I want the screens, messages and tutor texts to say Flow, Node, Step and Knowledge, so that the vocabulary is one.

## Implementation Decisions

- **Map.** A knowledge map holds steps with their tags and one locator per technology, the shape ADR 0007 defines. Flows, consents, doubts, history, run state and counters are not part of a map; they stay with the person's data and are keyed by step and technology as today.
- **Storage.** Every map is a database of its own with the same step shape. The default map is a read-only file inside the package; user and imported maps are files in a maps folder next to the person's data. A small registry in the person's database records each map: identifier, name, origin (default, mine, imported), enabled, position, whether it is the receiving map, and when it was made. The registry, not the files, is the source of truth for order and switches.
- **Layer order.** The default map is always lowest. User and imported maps are above it in the registry's order. A step on a technology is looked up from the top layer down among enabled maps; the first hit wins. A step name present in several maps on different technologies is one step with the union of its locators, each locator from the highest layer that has it.
- **Reading and writing.** The existing lookups by technology and name and the step listings read through the enabled maps in layer order instead of a user file plus one factory file. Saving a step, adding tags and adding a locator write to the receiving map. If no user map is receiving, saving a lesson is refused with a message that says how to create one.
- **Not confirmed on this machine.** Derived, not stored in the map: a step whose locator comes from the default map or an imported map and has no local success counted is shown as not confirmed. The existing confidence states and counters stay as they are, and a not-confirmed step runs as steps run today.
- **Maps and flows.** A flow keeps naming steps by name and technology. A node whose step is not found in any enabled map is refused before anything is touched, as in the model v2 rule, and the message says which map holds it when a disabled map does.
- **Operations.** Create empty (becomes receiving when none is), copy any map (a new user map with its content, becomes receiving), import (always a new imported map; validated for size and shape; refused with a plain reason), export (a file with the map's steps and tags only), switch on or off, reorder, mark receiving, delete a user or imported map (kept for an undo window like deleted flows, listed again after a reload, with an offer to export first), restore. The default map can be switched but not deleted or made receiving.
- **Export and import format.** One portable file holding a version, the map's name and its steps with tags and locators, extending the existing knowledge export so the older command keeps working or is replaced by the new one; no flows, consents or secrets are written, and a secret reference travels as a reference, never as a value.
- **Privacy.** Nothing read from a private technology's screen (control names, values, template images of it) appears in any listing, payload, export report or tutor answer, as in the earlier rules; step names and the program's process name are not screen content.
- **Content report.** A tool lists everything a map contains: programs and versions, step names, tags, sizes of template images, counts of secret references and any stored text field. The default map ships with an approval file that holds the approved report's fingerprint; a check fails when the shipped map's report differs from the approved one or holds a secret reference.
- **Default map.** Built after the mechanism exists, by the tutor teaching with the current rules on blank documents and clean instances of the programs; the person approves the report before it is packaged. Lessons taught with the first model are not reused.
- **Screen.** The Apps screen, its HTTP endpoints and its tests are replaced by Knowledge. Navigation is Home and Knowledge. Knowledge has two parts: the list of maps with the operations above, and the list of steps with the single filter of the node panel (one rule for names and tags). A step's detail lists its technologies with, for each, its state, permission with take back and give again, blocked with allow again, the relearn message to send to the tutor, and the private mark. The cards on Home that lead to a step land on its detail. First-day screen: "New flow" is offered when an enabled map holds a step; otherwise the existing message for the chat.
- **Upgrade.** On first start with this version, the steps and tags in the person's database from model v2 move into a first user map, which is receiving; nothing is lost; the default map is on.
- **Tutor tools.** `teach_step` saves into the receiving map and keeps its rules; the listing tool reads across enabled maps and returns, for each step, the map it comes from; a new tool describes a map's content report; a refusal message names the missing receiving map. The tutor does not create, delete or switch maps (the person does).
- **Teaching to drag.** `teach_step` accepts a drag: a source control with a point given as fractions of it, and a destination (the same control or another) with a point given as fractions. It is stored with the step and replayed by the engine's existing drag. No other geometry option is added.
- **Words.** Screens, messages and tutor texts say Flow, Node, Step and Knowledge; the glossary already carries them.
- **Seams (agreed).** Browser tests against the real HTTP API with the stand-in desktop and scheduler; MCP tests through an in-process client with the stand-in desktop. The package check (a built wheel carries the default map and starts with it) is done as the package was checked for the editor.

## Testing Decisions

- A good test drives what a person or the tutor can see: what Knowledge shows, what a node panel lists, what a tool answers, what a run touches. It does not assert table layouts or function names.
- Browser tests (opt-in `web` marker) cover the Knowledge screen (maps list, switches, receiving marker, step list with the filter, step detail per technology with permission, blocked, relearn and private), map operations (new, copy, import, export, delete with undo surviving a reload), the first day (button present with an enabled map that holds a step, absent otherwise) and the Home cards leading to a detail. They reuse the helpers that serve the editor over a temp database with the stand-in desktop and scheduler, and the persona harness, which must be rebuilt for maps.
- MCP tests use the in-process client: teaching into the receiving map, the refusal with no receiving map, listing across maps with each step's origin, private counting, the content report, and teaching a drag within one control and between two.
- Engine and database tests cover layer order (the top layer wins; the union of locators across maps), the not-confirmed mark and its clearing, a node whose map is off, the upgrade from the model v2 database, and the approval check failing on a changed or secret-bearing default map.
- Package check: a built wheel carries the default map, passes the approval check and starts with it enabled.
- The existing suites are the prior art; every test that names the Apps screen or the factory file is updated with the model. The full suites (unit, browser, web unit) and the linter pass at the end of every ticket.

## Out of Scope

- Phases 2 to 4 of ADR 0007: components with inputs and outputs, program icons, several programs in one run at the same time, an "open program" node, and universal steps such as a mouse move with noise.
- Ticket 11 of the model v2 spec (separate steps and locators tables); this spec builds on the step rows as they are.
- Sharing or importing flows or flow templates; syncing maps between machines; signing or trusting maps beyond the "not confirmed" mark; merging two maps; choosing a map per flow.
- The tutor creating, deleting or switching maps.
- Geometry options for dragging beyond fractions of a control; publishing to PyPI.

## Further Notes

- Building the default map needs the person present: the tutor acts on the person's real desktop (blank documents, one program at a time) and the person approves the content report at the end. That ticket cannot run unattended.
- The lessons given while testing the first model (Paint, Excel, Word) stay in the old database copy; they are not imported.
- Settled in the editor rethink and the model v2 spec and not mentioned here, so they stay: autosave, Undo after delete, Home attention cards, the daily time as one fact, the More menu, one filter in the node panel.
