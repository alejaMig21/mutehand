# Mutehand

A mini n8n for Windows desktop apps whose building blocks are taught by an agent. A deterministic apprentice replays what an AI tutor has taught it, and the user wires that knowledge, with system nodes, into flows that run and are scheduled without any agent.

## Language

### Roles

**Apprentice**:
The deterministic process that replays steps during a run. It never consults a language model and stops when anything is unexpected.
_Avoid_: Agent, bot, runner

**Tutor**:
An agent in Claude Code acting as teacher: it studies apps, teaches steps and recipes in lessons, and answers doubts. It may be absent during a run.
_Avoid_: Teacher agent, supervisor

### Knowledge

**Lesson**:
A teaching session in which the tutor teaches the apprentice steps and recipes about one topic. It always goes through the tutor, never through the editor.
_Avoid_: Skill, macro

**Step**:
One small, indivisible learned action, named by what it does ("Save") and never by a program. It holds one locator per technology it has been learned for, with its precondition, the action itself and the effect measured when it was taught. A step that writes text or selects keeps no effect, so runs neither trust nor reject it. A node of a flow uses it, and it is reusable.
_Avoid_: Task, action

**Key press**:
A step whose action is `press_key`: one named key or chord ("Shift + Right arrow") taken from a fixed list and learned with the step. The node says how many times to press it (its count, 1 to 10000). Select a part of a text by pressing a navigation key, then a selecting key, then styling it.
_Avoid_: Shortcut, hotkey

**Technology**:
The program, or kind of program, a step is learned for: Excel, Word, Paint. A node records the technology it acts on.
_Avoid_: App (on screen), platform

**Tag**:
A mark by which the filter finds a step or component. A technology tag comes by itself from where the step was learned; a pattern tag ("file", "mouse") is added by the tutor.
_Avoid_: Label, category

**Locator**:
How one step finds its control in one technology, through the locator ladder.
_Avoid_: Selector

**Universal step**:
A step with no technology. It shows in the filter only when its name or tags match what was typed.
_Avoid_: Global step

**Basic operation**:
A generic kind of action the system provides (write text in a field, press a button, read text, wait for a control, paste). A step is a basic operation bound to one app's control.
_Avoid_: Command, primitive

**Recipe**:
An ordered pattern of steps with holes for each app's own controls, reusable across apps. Dropped into a flow it expands into connected nodes.
_Avoid_: Macro, template

**Hole**:
The place in a recipe that one app fills with its own control.
_Avoid_: Slot, parameter

**Precondition**:
What must be true on screen before a step may run.
_Avoid_: Guard, requirement

**Effect**:
The measured change a step causes, drawn from a closed vocabulary (closed dialog, revealed, value changed, no change, pixels changed).
_Avoid_: Result, outcome

**Frame**:
The exact conditions in which a step was measured: window state and size, resolution, scale, language, theme. The app and its version belong to the App key, not the frame. A step replays only inside its frame.
_Avoid_: Environment, context, setup

**Relevance mask**:
The subset of a frame's fields that actually matter for one step.
_Avoid_: Filter

**App key**:
An app's identity: process name plus executable version.
_Avoid_: App id

**To revalidate**:
The status of a step whose app changed version. The step is kept but not trusted until re-measured.
_Avoid_: Stale, expired

**Trusted / suspect / rejected**:
Confidence states of a step, derived from its success and failure counters. Rejected can only be restored by a human.
_Avoid_: Good, bad

**Knowledge map**:
A set of what was learned, steps with their tags and one locator per technology, that can be switched on or off, copied, imported and exported. Maps stack as layers; the higher layer wins when two hold the same step on the same technology. Shown on screen as **Knowledge**. An exported map is one file (name, format version, steps, tags; never flows, consents, doubts, history or counters); the steps of a private technology are left out of it, with a count, since nothing read from its screen may leave. An import always makes a new map and never merges. A deleted map waits 10 minutes for an Undo, also after a reload.
_Avoid_: Library, pack, profile

**Default map**:
The knowledge map that ships inside the app: read-only, always the lowest layer, and can be turned off but not deleted. It is the factory layer of ADR 0003.
_Avoid_: Factory data, built-in

**User map**:
A knowledge map that belongs to one user and is never replaced by an update.
_Avoid_: Local data, custom data

**Receiving map**:
The one user map where what the tutor teaches is saved.
_Avoid_: Active map, target

**Not confirmed on this machine**:
The mark on a step that came from the default map or an import until it has worked once on this machine. On screen the
words "Not tried on this computer yet" stand for any step that has not worked here yet, whether it came from a map or was
taught in the chat and never run since (the list tag, which names the programs when a step is learned for several, the step
detail, the node card, the "Not tried yet" filter). It is not
"Has to be learned again after an update" (a step that worked here, and the program changed since) and not "Blocked".
A step with this mark is tried, never held back for a program version that differs from the one it was learned on.
_Avoid_: Unverified, untrusted, Not proven yet, It has not worked yet

**Display name** (of a program):
What a map calls a technology on screen ("Word" for winword.exe). It is data of the map, read before the name the
program declares about itself.

**Factory knowledge** and **User knowledge**:
Older names for the default map and the user maps.
_Avoid_: Using them in new text

**Origin**:
Whether a step came from factory knowledge or was taught locally.
_Avoid_: Source

**Study order**:
The sequence in which the tutor explores an app's controls to teach steps systematically.
_Avoid_: Crawl plan

### Locating

**Locator ladder**:
The ordered ways to find an action's target: accessibility identity, then geometry derived from a re-located element, then bounded template search. Absolute screen coordinates are never a rung.
_Avoid_: Fallback chain, selector

**Template**:
A stored image fragment a step uses on the last rung of the locator ladder.
_Avoid_: Screenshot, sprite

### Flows

**Workday**:
One scheduled execution of a flow on the user's PC.
_Avoid_: Job, batch

**Flow**:
A graph of nodes, with triggers, branching, conditions, joins and capped loops, that describes a workday. The screens use the same word.
_Avoid_: Workflow, pipeline, script, chore

**Component**:
A flow used as a node of another flow. It declares its own inputs and outputs, as many of each as it needs, and its technology tags are those of the steps inside it.
_Avoid_: Sub-flow, macro, composite step

**Title**:
The free text a person calls a flow, shown on screen. The flow's identifier, made from its first title, never changes and is what checkpoints, history and Windows tasks use.
_Avoid_: Showing the identifier as the name

**Node**:
One piece of a flow: a step, a component or a system node. A step node records the technology it acts on. The screens use the same word.
_Avoid_: Task, block, box

**System node**:
A node that comes with the app and needs no teaching: triggers, logic, loops, joins, waits and data handling.
_Avoid_: Built-in, utility node

**Trigger**:
A system node that starts a flow: by hand, or at a scheduled time.
_Avoid_: Event, starter

**Data**:
The one format in which every node takes in and gives out information: named fields, readable as text when a field needs text. Any node connects to any other because all of them speak it.
_Avoid_: Payload, item, message

**Run context**:
The Data a workday starts with.
_Avoid_: Variables, state

**Checkpoint**:
A saved point in a running flow from which it can resume after a stop.
_Avoid_: Snapshot, save state

**Physical input**:
Anything that acts on an app: mouse, keyboard, or an accessibility click or set-value, because all of them can take the foreground window (research 20). Every step needs it, so acting nodes never run at the same time as each other and pause while the person is active. Only reads (snapshot, find, get, capture) are free of it.
_Avoid_: Headed mode (a tool detail), UI input

### Safety

**Consent**:
The user's recorded yes to teaching the apprentice one sensitive action, scoped to an app, control and action.
_Avoid_: Permission, approval

**Consent gate**:
The rule that a sensitive action without a consent record is blocked, including anything the apprentice cannot read.
_Avoid_: Hard floor, blocklist

**Sensitive action**:
An action in a category that needs consent: password fields, system shortcuts, outward actions (send, publish, buy), and veto text.
_Avoid_: Dangerous action, risky action

**Secret reference**:
A pointer to a value kept in the Windows credential store. Steps and the tutor only ever hold the reference.
_Avoid_: Password field, stored credential

### Communication

**Tutor queue**:
The list of doubts the apprentice leaves for the tutor. The person sees it as cards that need attention on Home and as the reason under a stopped node, not as a screen of its own.
_Avoid_: Inbox, ticket list

**Doubt**:
One entry in the tutor queue: where the apprentice stopped, why, a structural capture, and its status (open, answered, dismissed). A person who presses "Try again" on a stopped flow closes it as answered, marked tried again, and a person who asks for help leaves a note on it while it stays open.
_Avoid_: Issue, error, question

**Structural capture**:
A summary of the screen made of roles and counts only, with no text, so private content never leaves the machine.
_Avoid_: Screenshot, dump

**Private app**:
An app whose content must not reach the tutor (chats, browsers, anything the user marks). When the tutor observes one it receives a structural capture instead of control names.
_Avoid_: Sensitive app, protected app

### Coexistence

**User pause**:
The apprentice halting a flow because the user touched the mouse or keyboard, then waiting for idle and re-verifying preconditions before resuming.
_Avoid_: Interruption, yield

**Emergency stop**:
The global hotkey that halts all automation at once.
_Avoid_: Kill switch
