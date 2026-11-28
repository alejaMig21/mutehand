// What the Knowledge screen says. Pure, so node can test it. Nothing here names a control of a private technology: the
// callers say `hidden` for those, and the words stay general.
import { appLabel } from './catalog.js'
import { searchMatches } from './search.js'

const VERBS = {
  click: 'Press', select: 'Select', type_value: 'Type into', type_secret: 'Type a password into', read_value: 'Read',
  paste_text: 'Paste into', press_keys: 'Send keys to', drag: 'Drag',
}
const quoted = (names) => names.map((name) => `“${name}”`).join(', ')
const many = (n, one, other) => `${n} ${n === 1 ? one : other}`

// A map in plain words: where it came from and how many steps it holds.
const ORIGINS = { default: 'Default map', mine: 'Mine', imported: 'Imported' }
export const mapWords = ({ origin, steps }) => `${ORIGINS[origin] ?? origin} · ${many(steps, 'step', 'steps')}`

// What moving a map did: the order decides which map wins when two know the same step on the same program.
export const movedWords = (name, direction) => `${name} moved ${direction}. It now wins over ${direction === 'up' ? 'more' : 'fewer'} maps.`

// The rows the one filter keeps: the node panel's rule, on the step's name, its tags and the programs it is learned for.
export const knowledgeList = (rows, query) => rows.filter((row) => searchMatches(query, row.name, [...row.tags, ...row.technologies.map((t) => appLabel(t.app))]))

// The note on a step's row, or null when nothing there needs the person.
export const noteWords = (row) => (row.problems ? { words: `${row.problems} ${row.problems === 1 ? 'needs' : 'need'} attention`, tone: 'warn' } : null)

// How far a technology of a step can be relied on, in plain words (the server's states, in the person's).
const STATES = {
  trusted: { words: 'Trusted', tone: 'ok' },
  suspect: { words: 'Not proven yet', tone: 'info' },
  to_revalidate: { words: 'Has to be learned again', tone: 'warn' },
  rejected: { words: 'Blocked', tone: 'bad' },
}
export const stateWords = ({ state }) => STATES[state] ?? { words: state.replaceAll('_', ' '), tone: 'info' }

// What a permission lets the apprentice do. "*" is every control of the technology.
export function permissionWords({ control, action }, hidden) {
  const verb = VERBS[action] ?? action.replaceAll('_', ' ')
  if (control === '*') return `${verb} anything`
  return `${verb} ${hidden ? 'a control' : `“${control}”`}`
}

// What stops working if the person takes a permission back: the flows, then the steps, from what the server found.
export function stopsWords({ stops }, hidden) {
  const { steps, flows } = stops
  const parts = []
  if (flows.length) parts.push(`${flows.length === 1 ? 'This flow' : 'These flows'} will stop: ${quoted(flows.map((flow) => flow.title))}.`)
  if (steps.length) {
    parts.push(hidden ? `${many(steps.length, 'step', 'steps')} will not run without it.`
      : steps.length === 1 ? `The step ${quoted(steps)} will not run without it.`
        : `These steps will not run without it: ${quoted(steps)}.`)
  }
  if (!parts.length) parts.push('No flow or step needs it now.')
  return parts.join(' ')
}

export const takeBackWords = (permission, hidden) => `${stopsWords(permission, hidden)} You can give it again on this step.`

// What giving a permission lets a step do. `needs` is what the step itself needs: {control, action}.
export const giveWords = (needs, hidden) => `It will ${permissionWords(needs, hidden)} without asking you each time.`

// Where a card on Home leads in Knowledge, or null when it leads nowhere: the step's own detail when the card knows which step
// it is about (a private technology's step comes as a handle, which the server resolves), else the steps of its technology.
export function knowledgeTarget(item) {
  const technology = { filter: appLabel(item.app || '') }
  if (item.kind === 'relearn') return item.steps.length === 1 ? { open: item.steps[0] } : technology
  if (item.kind === 'rejected') return { open: item.step }
  if (item.kind !== 'stopped') return null
  const blocked = item.rejected_by_person ?? []
  if (item.reason !== 'no_consent' && !blocked.length) return null
  if (item.step) return { open: item.step }
  return blocked.length === 1 ? { open: blocked[0].step } : item.app ? technology : null
}

// The words the person sends in a chat. Only the person starts anything with them.
export const teachMessage = (app) => `In Mutehand I want to teach another step in ${app}. `
  + `Please ask me what I want it to be able to do in ${app}, then teach it.`
