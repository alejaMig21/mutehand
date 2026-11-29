# Ticket 10: acceptance with non-technical personas on Knowledge and maps

Run on 2026-11-29 against `knowledge-maps` after tickets 01 to 09 (tip `893b1d5`), headless, screenshots only, no vocabulary given.
Harness: `tests/acceptance_server.py <first-day|first-day-real|first-day-step|everyday|many-apps> <short-empty-dir>`. Compared with the
last round in `.scratch/mutehand-v2/acceptance.md`.

## Scores

| Persona | Dataset | Result |
|---|---|---|
| casual | first-day (nothing known) | next 6/10, worked 3/10, 5 of 11 tries (nothing to act on) |
| casual | first-day-real (the real default map) | 7, 8, 10 of 11 |
| casual | everyday | 8, 8, 10 of 11 |
| casual | many-apps | 9, 8, 9 of 11 |
| casual | many-apps at 390 px | 3/10: could not add a first node |
| child | first-day | every tap visible 8/10, 9 of 37 taps dead |
| child | first-day-real | 8/10, 4 of 38 dead |
| child | everyday | 9/10, 3 of 42 dead (0 of 7 at 390 px) |
| child | many-apps | 8/10, 5 of 26 dead |
| elephant | first-day | 43 shocks, 43 clean, 0 data problems |
| elephant | first-day-real | 43, 43, 0 |
| elephant | everyday | 70, 69 clean (the one unclean was the tester removing every map through the API), 0 data problems |
| elephant | many-apps | 69, 69, 0 |

Reading: the first day with the real default map works for a casual person (10 of 11 tries); the empty first day is the case without
knowledge and stays a message that points to the chat. The elephant found no lost, duplicated or corrupted data across about 225 shocks
on maps (parallel copies, moves, switches, exports, imports of bad files, deletes with undo, reloads).

## Defects fixed (browser tests in `tests/test_km_persona_e2e.py`)

1. A copy of a map silently took the receiving role: the screen now says it; undoing the delete of the receiving map gives the role back; with no receiving map Knowledge says where lessons go.
2. Deleting a flow left its needs-attention card (with "Try again" for a flow that no longer exists): it goes at once.
3. "Winword" next to "Notepad": technology display names are data in the map ("Word", "Notepad"), part of the content report and its approval.
4. At 390 px the first node could not be found: the empty canvas now has an "Add a node" button that leads to the panel.
5. One wording for what has not worked on this computer yet ("Not tried on this computer yet") with a filter, and distinct from "Has to be learned again after an update" and "Blocked".
6. After taking a permission back, "Give permission" stands in the same place.
7. Export says the file name and that the browser keeps it in Downloads.
8. Notices: a new one replaces the old, green ones go after about 5 seconds, and they never cover row buttons.
9. A page error in the Copy fallback when the message left the page.
10. Default-map and imported steps were blocked by the version rule on every machine with another program version: they are now tried, and the normal doubt is left if the control is missing.

## Left on purpose

The empty first day has no New flow (the chat message); delete has Undo and no question; Close the program asks only when something would be lost; flows may share a name; 100 KB names are cut at 100 characters; same-instant switch clicks are not coalesced.
