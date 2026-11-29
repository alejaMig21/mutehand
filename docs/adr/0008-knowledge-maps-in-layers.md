---
status: accepted
---

# Knowledge is a stack of maps; the shipped default is the bottom layer; the Apps screen becomes Knowledge

With generic steps (ADR 0007) a new person has nothing to build a flow from until the tutor has taught something, so the first day is a dead
end without the chat. The person's view is that Mutehand automates behaviors, some tied to a program, not apps. We decided that what the
apprentice has learned is held in **knowledge maps** that stack as layers, that a default map ships with the app, and that the screen that
listed programs shows knowledge instead. This builds on ADR 0003 (a read-only factory layer and a user layer, user first): the factory
layer becomes the **default map**, and the user layer becomes any number of **user maps**.

- **A map holds only what was learned:** steps with their tags and one locator per technology. Flows, consents, doubts and history are not
  part of a map.
- **Layers:** the default map is shipped inside the package, read-only, and is always the lowest layer. User maps sit above it. Each map
  can be switched on or off, and exactly one user map is the **receiving map**: what the tutor teaches is saved there. When two enabled
  maps hold the same step on the same technology, the higher layer wins.
- **Operations:** create an empty map, copy another map (the copy becomes the receiving map), import a file (always a new map, never
  merged), export a map to a file, delete a user map (undoable for a while, and the person is offered an export first). The default map
  can be turned off but not deleted. With every map off, or none holding a step, only the chat can start a lesson, as before.
- **Not confirmed on this machine:** steps from the default map and from imported maps carry that mark until they have worked once here,
  using the confidence rule the apprentice already has.
- **The default map is built by teaching again.** The lessons given while testing the first model used the old names and are not carried
  over. The tutor teaches the default map anew with the rules of ADR 0007, on blank documents and clean program instances, and before it
  ships a tool lists everything the map contains (programs, versions, step names, sizes of template images, references to secrets) and the
  person approves that list. A map that holds personal text or a secret does not ship.
- **Screen:** Apps becomes **Knowledge** (screen word). Navigation is Home and Knowledge. Knowledge shows the list of maps and the list of
  steps with the single filter of ADR 0007. A step's detail shows, per technology, how it is learned (state, permission to take back or
  give again, blocked, to relearn after an update, private). What needs attention stays on Home.
- **First day:** "New flow" by hand is available when an enabled map holds at least one step.
- **Teaching to drag** (a drag from one point to another, each given as fractions of a control) is added to the tutor tools; no other
  geometry option is part of it.

## Considered options

- **One active map at a time.** Rejected: it forbids expanding the default map without copying it, and copying breaks the link with updates.
- **Flows inside a map.** Rejected: flows are the person's own work; sharing flow templates can come later on its own.
- **Keep Apps and add a Knowledge tab.** Rejected: it keeps programs as the unit and splits what a step is across two screens.
- **Ship the lessons taught during testing as they are.** Rejected: they use names and structure the model no longer allows.

## Consequences

- Storage of steps gains the idea of which map a step belongs to; reading looks through the enabled maps in layer order. This is built
  on the step rows of ADR 0007; ticket 11 (separate steps and locators) is independent and can come before or after.
- The Apps screen, its API and its tests are replaced; permissions, blocked steps, relearn and the private mark move to the step detail.
- The tutor tools save into the receiving map and list across enabled maps (with the map each step comes from).
- A first install ships with the default map on, so the first day is no longer empty for the programs it covers; for others the chat
  remains the way.
- A copy of the default map or an imported map keeps its steps "not confirmed" through a per-step table in the person's database (`map_borrowed`), so the mark follows where the content came from; the display names of technologies live in the map (`app_display`).
- Built in order: layers; the Knowledge screen; map management; tutor tools; teaching to drag; the first day; building and approving the
  default map; acceptance with non-technical personas.
