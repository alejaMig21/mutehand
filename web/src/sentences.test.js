import assert from 'node:assert/strict'
import test from 'node:test'
import { SYSTEM_NODES } from './catalog.js'
import { sentenceOf, workedWords } from './sentences.js'

const words = (...args) => sentenceOf(...args).join('')
const meta = (action, extra) => ({ app: 'paint.exe', action, locator: { role: 'button', name: 'Menu' }, ...extra })

test('each way a step acts has its own sentence, with the control and the app', () => {
  const said = Object.fromEntries(['click', 'select', 'drag', 'type_value', 'set_value', 'type_secret', 'read_value', 'paste_text', 'press_keys', 'press_key']
    .map((action) => [action, words({ step: 'open-menu' }, meta(action))]))

  assert.deepEqual(said, {
    click: 'Presses the Menu button in Paint.',
    select: 'Selects the Menu button in Paint.',
    drag: 'Drags the Menu button in Paint to another place.',
    type_value: 'Types text into the Menu button in Paint.',
    set_value: 'Replaces the text of the Menu button in Paint.',
    type_secret: 'Types a saved secret into the Menu button in Paint.',
    read_value: 'Reads what the Menu button shows in Paint.',
    paste_text: 'Pastes text into Paint where the cursor is, once it finds the Menu button.',
    press_keys: 'Types on the keyboard in Paint, once it finds the Menu button.',
    press_key: 'Presses a key in Paint, once it finds the Menu button.',
  })
  assert.equal(sentenceOf({ step: 'open-menu' }, meta('click'))[1], 'Menu') // the control stands apart, to be shown strong
  assert.equal(words({ step: 'x' }, meta('something_new')), 'Acts on the Menu button in Paint.')
})

test('a step that presses a key says which key, and how many times is left to its count field', () => {
  const press = (key) => words({ step: 'x', fields: { count: { value: 777 } } }, meta('press_key', { key }))
  assert.equal(press('shift+right'), 'Presses Shift + Right arrow in Paint, once it finds the Menu button.')
  assert.equal(press('ctrl+home'), 'Presses Ctrl + Home in Paint, once it finds the Menu button.')
  assert.equal(press('return'), 'Presses Enter in Paint, once it finds the Menu button.')
})

test('a control with no name, or a name that may be screen content of a private app, is only called by what it is', () => {
  const field = (extra) => meta('type_value', { locator: { role: 'textfield', name: 'Alice  from\naccounts' }, ...extra })

  assert.equal(words({ step: 'x' }, field()), 'Types text into the Alice from accounts text field in Paint.')
  assert.equal(words({ step: 'x' }, field({ private: true })), 'Types text into a text field in Paint.')
  assert.equal(words({ step: 'x' }, meta('click', { locator: { role: 'icon', name: ' ' } })), 'Presses an icon in Paint.')
})

test('every system node has a sentence of its own, never made of what was typed into it', () => {
  const said = SYSTEM_NODES.map((entry) => {
    const typed = Object.fromEntries(Object.entries(entry.node.fields ?? {})
      .map(([name, binding]) => [name, name === 'mode' ? binding : { value: 'typed-secret-value' }]))
    return words({ ...entry.node, fields: typed })
  })

  for (const sentence of said) {
    assert.match(sentence, /^[A-Z].+\.$/)
    assert.doesNotMatch(sentence, /typed-secret-value|cannot say/)
  }
  assert.equal(new Set(said).size, SYSTEM_NODES.length)
  assert.equal(words({ kind: 'stop' }), 'Ends the flow here on purpose.')
  assert.equal(words({ kind: 'if', on: 'a', equals: 'revealed' }),
    'Takes the yes path or the no path, depending on what an earlier node changed on screen.')
})

test('a repeat that runs one step says which step it repeats', () => {
  assert.equal(words({ kind: 'loop', step: 'open-menu', max_iterations: 7 }, meta('click')),
    'Repeats this until it reaches its limit: presses the Menu button in Paint.')
})

test('a step nobody taught says so, and names the hole of a recipe', () => {
  assert.equal(words({ step: 'x' }, { missing: true }, 'word.exe'), 'Nobody has taught this step for Word yet.')
  assert.equal(words({ step: 'x' }, { missing: true, hole: { recipe: 'send-message', hole: 'compose' } }, 'word.exe'),
    'The “compose” part of the recipe “send-message” has not been taught for Word yet.')
  assert.equal(words({ step: 'x' }, undefined, ''), 'Nobody has taught this step for this app yet.')
})

test('how often a step has worked is said only where it is counted', () => {
  const counts = (successes, failures, counted = true, not_tried = successes === 0 && failures === 0) => workedWords({ successes, failures, counted, not_tried })

  assert.equal(counts(4, 0), 'It has worked 4 times.')
  assert.equal(counts(1, 0), 'It has worked once.')
  assert.equal(counts(0, 0), 'Not tried on this computer yet.') // the one wording of every screen
  assert.equal(counts(4, 1), 'It has worked 4 times. Once it did not do what was expected.')
  assert.equal(counts(0, 2), '2 times it did not do what was expected.')
  assert.equal(counts(5, 0, true, true), 'Not tried on this computer yet.') // from a map: it worked elsewhere, not here
  assert.equal(counts(3, 0, false), '') // nothing on screen to compare with: nothing is counted
  assert.equal(workedWords(undefined), '')
})
