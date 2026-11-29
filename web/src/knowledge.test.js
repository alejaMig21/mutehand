import assert from 'node:assert/strict'
import test from 'node:test'
import { setAppNames } from './catalog.js'
import { MAX_MAP_BYTES, deletedWords, exportedWords, fileTooLarge, importedWords, restoredWords, copiedWords, pressWords, notTriedWords, NOT_TRIED, knowledgeList, knowledgeTarget, mapWords, movedWords, noteWords, permissionWords, stateWords, takeBackWords, teachMessage, giveWords } from './knowledge.js'
import { relearnMessage } from './stopped.js'

const tech = (app, extra) => ({ app, private: false, state: 'suspect', not_confirmed: false, not_tried: false, map: 'My knowledge', ...extra })
const row = (name, technologies, extra) => ({ name, action: 'click', tags: [], technologies, problems: 0, ...extra })
const stops = (steps, flows) => ({ steps, flows: flows.map((title) => ({ id: title, title })) })

test('typing a program lists the steps learned for it and typing a name lists every step of that name, as the node panel does', () => {
  setAppNames({ excel: 'Microsoft Excel' })
  const rows = [row('Save', [tech('excel.exe'), tech('paint.exe')]), row('Open', [tech('excel.exe')]), row('Print', [tech('word.exe')]),
    row('Draw', [tech('paint.exe')], { tags: ['mouse'] })]
  assert.deepEqual(knowledgeList(rows, 'Excel').map((r) => r.name), ['Save', 'Open'])
  assert.deepEqual(knowledgeList(rows, 'save').map((r) => r.name), ['Save'])
  assert.deepEqual(knowledgeList(rows, 'MOUSE').map((r) => r.name), ['Draw'])
  assert.deepEqual(knowledgeList(rows, '  ').map((r) => r.name), ['Save', 'Open', 'Print', 'Draw'])
  assert.deepEqual(knowledgeList(rows, 'zzz'), [])
  setAppNames({})
})

test('a private technology is found by its name like any other and its control is never part of what is searched', () => {
  const rows = [row('Send message', [tech('telegram.exe', { private: true })])]
  assert.equal(knowledgeList(rows, 'telegram').length, 1)
  assert.equal(knowledgeList(rows, 'send').length, 1)
})

test('a row has a note only when something needs the person', () => {
  assert.equal(noteWords(row('Save', [])), null)
  assert.deepEqual(noteWords(row('Save', [], { problems: 1 })), { words: '1 needs attention', tone: 'warn' })
  assert.deepEqual(noteWords(row('Save', [], { problems: 2 })), { words: '2 need attention', tone: 'warn' })
})

test('a step that presses a key says which one, and no other step says anything', () => {
  assert.equal(pressWords({ action: 'press_key', key: 'shift+right' }), 'Presses Shift + Right arrow')
  assert.equal(pressWords({ action: 'click', key: null }), '')
})

test('a technology says in plain words how far it can be trusted', () => {
  assert.deepEqual(stateWords(tech('a.exe', { state: 'trusted' })), { words: 'Trusted', tone: 'ok' })
  assert.deepEqual(stateWords(tech('a.exe', { state: 'suspect' })), { words: 'Worked here, not trusted yet', tone: 'info' })
  assert.deepEqual(stateWords(tech('a.exe', { state: 'suspect', not_tried: true })), { words: 'Not tried on this computer yet', tone: 'info' })
  assert.deepEqual(stateWords(tech('a.exe', { state: 'to_revalidate' })), { words: 'Has to be learned again after an update', tone: 'warn' })
  assert.deepEqual(stateWords(tech('a.exe', { state: 'rejected' })), { words: 'Blocked', tone: 'bad' })
})

test('a permission is said as what it lets the apprentice do, and a private app keeps its control to itself', () => {
  assert.equal(permissionWords({ control: 'Send', action: 'click' }, false), 'Press “Send”')
  assert.equal(permissionWords({ control: 'Subject', action: 'type_value' }, false), 'Type into “Subject”')
  assert.equal(permissionWords({ control: 'File name', action: 'set_value' }, false), 'Replace the text of “File name”')
  assert.equal(permissionWords({ control: 'Body', action: 'press_key' }, false), 'Press a key in “Body”')
  assert.equal(permissionWords({ control: '*', action: 'click' }, false), 'Press anything')
  assert.equal(permissionWords({ control: 'Chat with Ana', action: 'click' }, true), 'Press a control')
  assert.equal(permissionWords({ control: 'x', action: 'something_new' }, false), 'something new “x”')
})

test('taking a permission back says which flows and steps stop working, by the data it was given', () => {
  const both = takeBackWords({ stops: stops(['Send', 'Send again'], ['Weekly report', 'Rent']) }, false)
  assert.match(both, /These flows will stop: “Weekly report”, “Rent”\./)
  assert.match(both, /These steps will not run without it: “Send”, “Send again”\./)
  assert.match(takeBackWords({ stops: stops(['Send'], []) }, false), /^The step “Send” will not run without it\./)
  assert.match(takeBackWords({ stops: stops([], []) }, false), /^No flow or step needs it now\./)
  const hidden = takeBackWords({ stops: stops(['Chat with Ana', 'Bank 4471'], ['Pay']) }, true)
  assert.match(hidden, /2 steps will not run without it\./)
  assert.doesNotMatch(hidden, /Ana|4471/)
})

test('taking a permission back says where to give it again, and nothing when no step could use it', () => {
  assert.match(takeBackWords({ stops: stops(['Send'], []) }, false, true), /You can give it again here\./)
  assert.match(takeBackWords({ stops: stops(['Send'], []) }, false, false), /give it again on the step that needs it/)
  assert.doesNotMatch(takeBackWords({ stops: stops([], []) }, false, false), /give it again/)
})

test('one wording says a step has not worked on this computer yet, on a row and in the filter', () => {
  assert.equal(NOT_TRIED, 'Not tried on this computer yet')
  assert.equal(notTriedWords(row('Save', [tech('b.exe', { not_tried: true })])), NOT_TRIED) // one program: nothing to tell apart
  // several programs: the ones it has not worked on are named, by the names the person reads
  setAppNames({ winword: 'Word' })
  assert.equal(notTriedWords(row('Save', [tech('winword.exe', { not_tried: true }), tech('notepad.exe', { not_tried: true }), tech('a.exe')])), `${NOT_TRIED}: Notepad, Word`)
  assert.equal(notTriedWords(row('Save', ['a', 'b', 'c', 'd', 'e'].map((a) => tech(`${a}.exe`, { not_tried: true })))), `${NOT_TRIED}: A, B, C +2 more`)
  setAppNames({})
  assert.equal(notTriedWords(row('Save', [tech('a.exe')])), null)
  const rows = [row('Save', [tech('a.exe', { not_tried: true })]), row('Open', [tech('a.exe')])]
  assert.deepEqual(knowledgeList(rows, '', true).map((r) => r.name), ['Save'])
  assert.deepEqual(knowledgeList(rows, 'open', true), [])
})

test('giving a permission says what it lets the step do without asking', () => {
  assert.equal(giveWords({ control: 'Send', action: 'click' }, false), 'It will Press “Send” without asking you each time.')
  assert.equal(giveWords({ control: 'h1', action: 'click' }, true), 'It will Press a control without asking you each time.')
})

test('a card on Home leads to the step it is about, or to the steps of its program when it is about several', () => {
  assert.deepEqual(knowledgeTarget({ kind: 'relearn', app: 'excel.exe', steps: ['Save'] }), { open: 'Save' })
  assert.deepEqual(knowledgeTarget({ kind: 'relearn', app: 'excel.exe', steps: ['Save', 'Open'] }), { filter: 'Excel' })
  assert.deepEqual(knowledgeTarget({ kind: 'relearn', app: 'telegram.exe', steps: [], private: true }), { filter: 'Telegram' })
  assert.deepEqual(knowledgeTarget({ kind: 'rejected', app: 'excel.exe', step: 'Save' }), { open: 'Save' })
  const stopped = { kind: 'stopped', app: 'mail.exe', step: 'Send it', reason: 'no_consent', rejected_by_person: [] }
  assert.deepEqual(knowledgeTarget(stopped), { open: 'Send it' }) // the permission it is waiting for
  assert.deepEqual(knowledgeTarget({ ...stopped, step: null, private: true }), { filter: 'Mail' })
  assert.deepEqual(knowledgeTarget({ ...stopped, reason: 'rejected', rejected_by_person: [{ app: 'mail.exe', step: 'h1' }] }), { open: 'Send it' })
  assert.deepEqual(knowledgeTarget({ ...stopped, step: null, reason: 'x', rejected_by_person: [{ app: 'mail.exe', step: 'h1' }] }), { open: 'h1' })
})

test('a card that is not about a step or a permission leads nowhere', () => {
  assert.equal(knowledgeTarget({ kind: 'setup', id: 'x' }), null)
  assert.equal(knowledgeTarget({ kind: 'notice', id: 'x' }), null)
  assert.equal(knowledgeTarget({ kind: 'stopped', app: 'mail.exe', step: 'Open', reason: 'control_not_found', rejected_by_person: [] }), null)
})

test('the messages to send name the app and never start anything', () => {
  assert.match(teachMessage('Excel'), /^In Mutehand I want to teach another step in Excel\./)
  const update = relearnMessage('Excel')
  assert.match(update, /Excel was updated and its steps have to be learned again/)
  assert.doesNotMatch(update, /Claude Code|folder/) // plain words for a person who does not know the vocabulary
})

test('a map says what it is in plain words: its origin and how many steps it holds', () => {
  assert.equal(mapWords({ origin: 'default', steps: 12 }), 'Default map · 12 steps')
  assert.equal(mapWords({ origin: 'mine', steps: 1 }), 'Mine · 1 step')
  assert.equal(mapWords({ origin: 'imported', steps: 0 }), 'Imported · 0 steps')
})

test('what moving a map did is said in words that name the map and the effect', () => {
  assert.equal(movedWords('Taxes', 'down'), 'Taxes moved down. It now wins over fewer maps.')
  assert.equal(movedWords('Taxes', 'up'), 'Taxes moved up. It now wins over more maps.')
})

test('deleting a map says it can be undone, and who receives lessons now when it was the one that did', () => {
  const left = [{ name: 'Default knowledge', receiving: false }, { name: 'Taxes', receiving: true }]
  assert.equal(deletedWords({ name: 'Notes', receiving: false }, left), 'Deleted Notes. You can undo this for 10 minutes.')
  assert.equal(deletedWords({ name: 'Notes', receiving: true }, left), 'Deleted Notes. You can undo this for 10 minutes. Lessons are now saved in Taxes.')
  assert.equal(deletedWords({ name: 'Notes', receiving: true }, [left[0]]),
    'Deleted Notes. You can undo this for 10 minutes. No map receives lessons now: create one to teach again.')
})

test('an import says the steps are not confirmed here, an export says what stayed out and an undo says the map is back', () => {
  assert.equal(importedWords({ name: 'Taxes 2', steps: 3 }), 'Imported Taxes 2 with 3 steps. Not tried on this computer yet: they are tried the first time a flow uses them.')
  assert.equal(importedWords({ name: 'Notes', steps: 1 }), 'Imported Notes with 1 step. Not tried on this computer yet: it is tried the first time a flow uses it.')
  assert.equal(exportedWords('Notes', 'notes.mutehand-map.json', 0), 'Exported Notes. Saved as notes.mutehand-map.json in your Downloads folder.')
  assert.equal(exportedWords('Notes', 'notes.mutehand-map.json', 1), 'Exported Notes. Saved as notes.mutehand-map.json in your Downloads folder. 1 step of a private program was left out.')
  assert.equal(exportedWords('Notes', 'n.json', 4), 'Exported Notes. Saved as n.json in your Downloads folder. 4 steps of private programs were left out.')
  assert.equal(restoredWords('Notes'), 'Notes is back, with its place and its switch.')
  assert.equal(restoredWords('Notes', true), 'Notes is back, with its place and its switch. Lessons are saved in it again.')
  assert.equal(copiedWords('Notes', { name: 'Notes copy', receiving: true }), 'Copied Notes. Lessons are now saved in Notes copy.')
})

test('a file over the limit is refused before it is read, with the reason', () => {
  assert.equal(fileTooLarge(MAX_MAP_BYTES), null)
  assert.match(fileTooLarge(MAX_MAP_BYTES + 1), /too large.*16 MB/)
})
