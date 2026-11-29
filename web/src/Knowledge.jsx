import { Fragment, useEffect, useRef, useState } from 'react'
import { api, encode } from './api.js'
import { appLabel, chipFor } from './catalog.js'
import ChatMessage from './ChatMessage.jsx'
import { TeachFirst } from './FirstDay.jsx'
import { Icon } from './icons.jsx'
import { giveWords, NOT_TRIED, knowledgeList, noteWords, notTriedWords, permissionWords, pressWords, stateWords, stopsWords, takeBackWords, teachMessage } from './knowledge.js'
import Maps from './Maps.jsx'
import Screen from './Screen.jsx'
import { relearnMessage } from './stopped.js'
import { useLoad } from './useLoad.js'
import { whyWords } from './words.js'

const PAGE = 14 // rows shown before "Show more"
const MAX_SEARCH = 200 // a pasted wall of text must never become more than a short filter
const SHOWN_PROGRAMS = 3 // a row names this many programs and counts the rest

// What the apprentice knows, one row per step. The filter is the node panel's: a step is found by its name, its tags and the
// programs it is learned for. A step opens under its row, program by program: how far it can be trusted, what it may do
// without asking, why it is blocked, what to do when its program was updated, and whether the program is private.
// `target` is where a card on Home leads: {open: a step} or {filter: a program}; `onTarget` tells the app it was taken.
export default function Knowledge({ target, onTarget }) {
  const [typed, setTyped] = useState('')
  const [shown, setShown] = useState(PAGE)
  const [notTried, setNotTried] = useState(false) // the chip: only the steps that have not worked on this computer yet
  const [open, setOpen] = useState(null)
  const [said, setSaid] = useState('')
  const back = useRef(null) // the row an opened step was opened from: the focus returns to it
  const load = useLoad('/api/knowledge', { keep: true })
  const { reload } = load
  const query = typed.trim()
  const rows = knowledgeList(load.data, query, notTried)

  useEffect(() => { // a lesson in a chat, or a run, may have changed what is true
    window.addEventListener('focus', reload)
    return () => window.removeEventListener('focus', reload)
  }, [reload])

  useEffect(() => {
    if (open === null && back.current) {
      document.querySelector(`[data-testid="step-row-${back.current}"]`)?.focus()
      back.current = null
    }
  }, [open])

  useEffect(() => { // a card on Home led here
    if (!target) return
    onTarget()
    if (target.filter) { setTyped(target.filter); setOpen(null); setShown(PAGE) }
    if (target.open) {
      api(`/api/knowledge/${encode(target.open)}`).then((step) => { setTyped(''); setOpen(step.name) },
        () => setSaid('That step is not here any more.'))
    }
  }, [target]) // eslint-disable-line react-hooks/exhaustive-deps -- a target is taken once

  useEffect(() => { // the row of an opened step is on the screen, however far down the list it is
    const at = rows.findIndex((row) => row.name === open)
    if (at >= shown) setShown(at + 1)
  }, [open, rows.length]) // eslint-disable-line react-hooks/exhaustive-deps

  const filter = (text) => { setTyped(text.slice(0, MAX_SEARCH)); setShown(PAGE) }
  const choose = (name) => { back.current = name; setSaid(''); setOpen(open === name ? null : name) }
  const changed = (words) => { setSaid(words); reload() }
  // a map was switched or copied: the steps listed may be others now, and an open step may be gone
  const mapsChanged = (words, { steps } = {}) => { setSaid(words); if (steps) { setOpen(null); reload() } }

  return (
    <div className="home knowledge">
      <Screen title="Knowledge" help="What it has learned, step by step." load={load} said={said} isEmpty={rows.length === 0}
        emptyId={query || notTried ? 'knowledge-none' : 'knowledge-empty'}
        empty={query ? `No step matches “${query}”.` : notTried ? 'Every step has worked on this computer.' : <><p>It has not learned any step yet.</p><TeachFirst /></>}
        above={(
          <>
            <Maps onChanged={mapsChanged} />
            <h2 className="steps-title">Steps</h2>
            <div className="knowledge-search" role="search">
              <label htmlFor="knowledge-search">Find a step</label>
              <div>
                <input id="knowledge-search" data-testid="knowledge-search" type="search" value={typed} maxLength={MAX_SEARCH}
                  placeholder="for example: Save, or Excel" onChange={(e) => filter(e.target.value)} />
                <button type="button" className="filter-chip" data-testid="filter-not-tried" aria-pressed={notTried}
                  onClick={() => { setNotTried(!notTried); setShown(PAGE) }}>Not tried yet</button>
              </div>
            </div>
          </>
        )}>
        <ul className="knowledge-grid">
          {rows.slice(0, shown).map((row) => {
            const note = noteWords(row)
            const untried = notTriedWords(row)
            const programs = [...new Set(row.technologies.map((t) => appLabel(t.app)))].sort((a, b) => a.localeCompare(b))
            const maps = [...new Set(row.technologies.map((t) => t.map).filter(Boolean))]
            return (
              <Fragment key={row.name}>
                <li>
                  <button className="app-row" data-testid={`step-row-${row.name}`} aria-expanded={open === row.name} onClick={() => choose(row.name)}>
                    <span className="app-words">
                      <b>{row.name}</b>
                      <span className="muted" title={programs.join(', ')}>
                        {programs.slice(0, SHOWN_PROGRAMS).join(', ')}{programs.length > SHOWN_PROGRAMS && ` +${programs.length - SHOWN_PROGRAMS} more`}
                      </span>
                      {pressWords(row) && <span className="muted">{pressWords(row)}</span>}
                      {row.tags.length > 0 && <span className="muted">Tags: {row.tags.join(', ')}</span>}
                      {maps.length > 0 && <span className="muted">From {maps.join(', ')}</span>}
                    </span>
                    {(note || untried) && (
                      <span className="app-notes">
                        {note && <span className={`app-note tone-${note.tone}`}>{note.words}</span>}
                        {untried && <span className="app-note tone-info" data-testid={`row-not-tried-${row.name}`}>{untried}</span>}
                      </span>
                    )}
                    <Icon name="chevron" size={20} />
                  </button>
                </li>
                {/* the card opens under its row: what is above it, and the row itself, stay where they are */}
                {open === row.name && <li className="app-card-slot"><StepCard name={open} onClose={() => choose(open)} onChanged={changed} /></li>}
              </Fragment>
            )
          })}
        </ul>
        {rows.length > shown && (
          <p className="knowledge-more">
            <button data-testid="knowledge-show-more" onClick={() => setShown(shown + PAGE)}>Show {rows.length - shown} more steps</button>
          </p>
        )}
      </Screen>
    </div>
  )
}

function StepCard({ name, onClose, onChanged }) {
  const load = useLoad(`/api/knowledge/${encode(name)}`, { keep: true })
  const detail = load.data
  const heading = useRef(null)
  const order = useRef([]) // the programs stay in the order they were first shown: what was fixed must not move under the finger
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
    heading.current?.scrollIntoView({ block: 'nearest' }) // moves the page only when the card is not in view
  }, [])

  const ready = !load.loading && !load.loadError && detail.technologies
  if (ready) for (const { app } of detail.technologies) if (!order.current.includes(app)) order.current.push(app)
  const technologies = ready ? [...detail.technologies].sort((a, b) => order.current.indexOf(a.app) - order.current.indexOf(b.app)) : []
  const done = (words) => { load.reload(); onChanged(words) }

  return (
    <section className="app-card" data-testid={`step-card-${name}`} aria-labelledby="step-card-title">
      <header>
        <div className="app-words">
          <h2 id="step-card-title" tabIndex={-1} ref={heading}>{name}</h2>
          {ready && pressWords(detail) && <span className="muted">{pressWords(detail)}</span>}
          {ready && detail.tags.length > 0 && <span className="muted">Tags: {detail.tags.join(', ')}</span>}
        </div>
        <button data-testid="step-close" onClick={onClose}>Close <Icon name="chevronup" size={20} /></button>
      </header>
      {load.loadError && (
        <div className="error" role="alert"><span>This step could not be read. {load.loadError}</span>
          <button onClick={load.reload}>Try again</button></div>
      )}
      {technologies.map((tech) => <Technology key={tech.app} tech={tech} name={name} onChanged={done} />)}
    </section>
  )
}

// One program a step is learned for: its state, what is blocked or has to be learned again, what it may do without asking,
// and whether the program is private.
function Technology({ tech, name, onChanged }) {
  const label = appLabel(tech.app)
  const chip = chipFor(tech.app)
  const state = stateWords(tech)
  const id = `tech-${tech.app}`
  const [allowed, setAllowed] = useState('') // what was said when it was allowed again: it stays where it was pressed
  // a permission just taken back stays where it was, with the way to give it again: {permission, at}
  const [back, setBack] = useState(null)
  const sameOne = (a, b) => a.control === b.control && a.action === b.action
  const items = tech.permissions.map((permission) => ({ permission }))
  if (back && !tech.permissions.some((p) => sameOne(p, back.permission))) items.splice(Math.min(back.at, items.length), 0, { permission: back.permission, taken: true })
  const given = (words) => { setBack(null); onChanged(words) }

  return (
    <section className="tech" data-testid={id} aria-labelledby={`${id}-title`}>
      <header>
        <span className="chip" style={{ background: chip.colour }} aria-hidden="true">{chip.letter}</span>
        <div className="app-words">
          <h3 id={`${id}-title`}>{label}</h3>
          <span className="muted">
            <span className={`tech-state tone-${state.tone}`} data-testid={`state-${tech.app}`}>{state.words}</span>
            {tech.map && ` · From ${tech.map.name}`}
          </span>
        </div>
      </header>
      {tech.not_confirmed && (
        <p className="muted" data-testid={`not-confirmed-${tech.app}`}>
          {tech.state === 'suspect' ? 'Learned somewhere else: a flow tries it the first time it uses it.' : `${NOT_TRIED}.`}
        </p>
      )}
      {allowed
        ? <p className="app-problem app-allowed" role="status" data-testid={`allowed-${tech.app}`}><Icon name="checkcircle" size={24} /> {allowed}</p>
        : tech.state === 'rejected' && <Blocked tech={tech} name={name} onAllowed={(words) => { setAllowed(words); onChanged(words) }} />}
      {tech.state === 'to_revalidate' && <Relearn tech={tech} label={label} />}
      <div className="app-permissions">
        <h4>Allowed without asking</h4>
        {tech.needs_permission && !tech.permitted && !(back && back.permission.for_step) && <Give tech={tech} name={name} onChanged={onChanged} />}
        {items.length > 0 ? (
          <ul>
            {items.map(({ permission, taken }, at) => taken
              ? <TakenBack key={`${permission.control}/${permission.action}`} permission={permission} tech={tech} name={name} onGiven={given} />
              : (
                <Permission key={`${permission.control}/${permission.action}`} permission={permission} hidden={tech.private} app={tech.app}
                  here={tech.needs_permission && permission.for_step} onTakenBack={() => setBack({ permission, at })} onChanged={onChanged} />
              ))}
          </ul>
        ) : <p className="muted" data-testid={`no-permissions-${tech.app}`}>You have not given it any permission.</p>}
      </div>
      <Private tech={tech} label={label} onChanged={onChanged} />
      <Teach name={label} app={tech.app} />
    </section>
  )
}

// The message for this program: the tutor finds which steps have to be learned again.
function Relearn({ tech, label }) {
  const [message, setMessage] = useState(false)
  return (
    <div className="app-problem" data-testid={`relearn-${tech.app}`}>
      <Icon name="alert" size={24} />
      <p><b>{label} was updated.</b> This step has to be learned again.</p>
      <button data-testid={`message-relearn-${tech.app}`} aria-expanded={message} onClick={() => setMessage(!message)}
        aria-label={`${message ? 'Hide the message' : 'Show me the message to copy'}: ${label}`}>
        <Icon name="chat" size={20} /> {message ? 'Hide the message' : 'Show me the message to copy'}
      </button>
      {message && <div className="help-panel"><ChatMessage message={relearnMessage(label)} /></div>}
    </div>
  )
}

function Blocked({ tech, name, onAllowed }) {
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const label = appLabel(tech.app)

  async function allow() {
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      await api(`/api/steps/${encode(tech.app)}/${encode(name)}/restore`, { method: 'POST' })
      onAllowed(`“${name}” is allowed again in ${label}.`)
    } catch (e) {
      setProblem(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app-problem" data-testid={`blocked-${tech.app}`}>
      <Icon name="alert" size={24} />
      <p><b>Blocked.</b> {tech.private && tech.why?.kind !== 'person' ? 'It did not do what it was taught to do the last time it ran.' : whyWords(tech.why)}</p>
      <button className="primary" data-testid={`allow-again-${tech.app}`} aria-disabled={busy || undefined}
        aria-label={`Allow again: ${name} in ${label}`} onClick={allow}>Allow again</button>
      {problem && <p className="stopped-problem" role="alert">{problem}</p>}
    </div>
  )
}

// A question with a safe answer: it opens under its button, the safe answer has the focus and Escape closes it.
function useAsk() {
  const [asking, setAsking] = useState(false)
  const keep = useRef(null)
  const toggle = useRef(null)
  useEffect(() => { if (asking) keep.current?.focus() }, [asking])
  const onKeyDown = (e) => { if (e.key === 'Escape' && asking) { e.stopPropagation(); setAsking(false); toggle.current?.focus() } }
  return { asking, setAsking, keep, toggle, onKeyDown }
}

// The permission this step needs and does not have: it was taken back, or never given.
function Give({ tech, name, onChanged }) {
  const ask = useAsk()
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const phrase = permissionWords(tech.needs, tech.private)

  async function give() {
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      await api(`/api/steps/${encode(tech.app)}/${encode(name)}/permission`, { method: 'POST' })
      onChanged(`Permission given: ${phrase}.`)
    } catch (e) {
      setProblem(e.message)
      setBusy(false)
    }
  }

  return (
    <div className="app-problem" data-testid={`give-${tech.app}`} onKeyDown={ask.onKeyDown}>
      <Icon name="alert" size={24} />
      <p><b>Not allowed yet.</b> {phrase} needs your permission. A flow that uses this step stops until you give it.</p>
      <button className="primary" data-testid={`give-permission-${tech.app}`} ref={ask.toggle} aria-expanded={ask.asking}
        aria-label={`Give permission: ${phrase}`} onClick={() => ask.setAsking(!ask.asking)}>Give permission</button>
      {problem && <p className="stopped-problem" role="alert">{problem}</p>}
      {ask.asking && (
        <div className="take-back-ask" data-testid="give-ask" role="group" aria-label={`Give permission: ${phrase}`}>
          <p>{giveWords(tech.needs, tech.private)}</p>
          <button className="primary" data-testid="give-yes" aria-disabled={busy || undefined} onClick={give}>Give it</button>
          <button data-testid="give-no" ref={ask.keep} onClick={() => ask.setAsking(false)}>Not now</button>
        </div>
      )}
    </div>
  )
}

// A permission that was just taken back, where it was: the way to give it again is here when the step needs it.
function TakenBack({ permission, tech, name, onGiven }) {
  const phrase = permissionWords(permission, tech.private)
  const needed = tech.needs_permission && !tech.permitted && permission.for_step
  return (
    <li data-testid={`taken-back-${tech.app}-${permission.control}-${permission.action}`}>
      <span>Taken back: {phrase}.</span>
      {needed ? <Give tech={tech} name={name} onChanged={onGiven} />
        : <p className="muted">{permission.stops.steps.length ? 'You can give it again on the step that needs it.' : 'A permission is given when a step is taught in the chat; nothing needs this one now.'}</p>}
    </li>
  )
}

function Permission({ permission, hidden: secret, app, here, onTakenBack, onChanged }) {
  const ask = useAsk()
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const phrase = permissionWords(permission, secret)
  const id = `${app}-${permission.control}-${permission.action}`

  async function takeBack() {
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      const { app: owner, control, action } = permission
      await api('/api/consents', { method: 'DELETE', body: { app: owner, control, action } })
      onTakenBack()
      onChanged(`Permission taken back: ${phrase}. ${stopsWords(permission, secret)}`)
    } catch (e) {
      setProblem(e.message)
      setBusy(false)
    }
  }

  return (
    <li data-testid={`permission-${id}`} onKeyDown={ask.onKeyDown}>
      <span>{phrase}</span>
      <button data-testid={`take-back-${id}`} ref={ask.toggle} aria-expanded={ask.asking} aria-label={`Take back: ${phrase}`}
        onClick={() => ask.setAsking(!ask.asking)}>Take back</button>
      {problem && <p className="stopped-problem" role="alert">{problem}</p>}
      {ask.asking && (
        <div className="take-back-ask" data-testid="take-back-ask" role="group" aria-label={`Take back: ${phrase}`}>
          <p>{takeBackWords(permission, secret, here)}</p>
          <button className="primary" data-testid="take-back-yes" aria-disabled={busy || undefined} onClick={takeBack}>Take it back</button>
          <button data-testid="take-back-no" ref={ask.keep} onClick={() => ask.setAsking(false)}>Keep it</button>
        </div>
      )}
    </li>
  )
}

// Making a program private cannot be undone here, so it asks first.
function Private({ tech, label, onChanged }) {
  const ask = useAsk()
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  if (tech.private) {
    return <p className="muted" data-testid={`private-${tech.app}`}><Icon name="lock" size={16} /> Private: nothing read from {label}’s screen is shown or sent.</p>
  }

  async function mark() {
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      await api(`/api/technologies/${encode(tech.app)}/private`, { method: 'POST' })
      onChanged(`${label} is private now.`)
    } catch (e) {
      setProblem(e.message)
      setBusy(false)
    }
  }

  return (
    <div className="app-private" onKeyDown={ask.onKeyDown}>
      <button data-testid={`make-private-${tech.app}`} ref={ask.toggle} aria-expanded={ask.asking} onClick={() => ask.setAsking(!ask.asking)}>
        <Icon name="lock" size={20} /> Keep {label} private
      </button>
      {problem && <p className="stopped-problem" role="alert">{problem}</p>}
      {ask.asking && (
        <div className="take-back-ask" data-testid="private-ask" role="group" aria-label={`Keep ${label} private`}>
          <p>Its steps will show by name only, and nothing read from its screen will be shown or sent. This cannot be undone here.</p>
          <button className="primary" data-testid="private-yes" aria-disabled={busy || undefined} onClick={mark}>Keep it private</button>
          <button data-testid="private-no" ref={ask.keep} onClick={() => ask.setAsking(false)}>Cancel</button>
        </div>
      )}
    </div>
  )
}

function Teach({ name, app }) {
  const [shown, setShown] = useState(false)
  return (
    <div className="app-teach">
      <button data-testid={`teach-${app}`} aria-expanded={shown} onClick={() => setShown(!shown)}>
        <Icon name="plus" size={20} /> Teach another {name} step
      </button>
      {shown && <div className="help-panel"><ChatMessage message={teachMessage(name)} /></div>}
    </div>
  )
}
