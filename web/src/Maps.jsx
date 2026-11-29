import { useEffect, useRef, useState } from 'react'
import { api, encode } from './api.js'
import { Icon } from './icons.jsx'
import { copiedWords, deletedWords, exportedWords, fileTooLarge, importedWords, mapWords, movedWords, NOT_TRIED, restoredWords } from './knowledge.js'
import { useLoad } from './useLoad.js'

const MAX_NAME = 60

// The maps of knowledge: the default map that ships with the app, then the person's own, the first of them winning when two
// know the same step for the same program. Each can be switched on or off; one of the person's receives what the tutor
// teaches; they can be reordered, started empty, copied, imported from a file, exported to one, and deleted (with an Undo that
// is offered again after a reload). `onChanged(words, {steps})` tells the screen what was done, and whether the steps it lists
// may have changed.
export default function Maps({ onChanged }) {
  const load = useLoad('/api/maps', { keep: true })
  const { reload } = load
  const [problem, setProblem] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(null) // the map the delete question is about: {map, place}
  const [deleted, setDeleted] = useState([]) // maps deleted lately, newest first: {id, name, steps, at}; `at` is where its row was
  const focusAfter = useRef(null) // a moved map keeps the focus on its own button, wherever the list put it
  const opener = useRef(null) // the button that opened the question: the focus goes back to it
  const focusUndo = useRef(false) // a map was just deleted here: the way back gets the focus
  const undo = useRef(null)
  const restoredFocus = useRef(null)

  // what the server answered to the last change, shown at once; the list read again takes over from it
  const [answered, setAnswered] = useState(null)
  useEffect(() => setAnswered(null), [load.data])
  const maps = answered ?? (Array.isArray(load.data) ? load.data : [])
  const base = maps.filter((m) => m.origin === 'default')
  const mine = maps.filter((m) => m.origin !== 'default')
  // a lesson is refused when no map of the person's is both switched on and the one that receives
  const nowhere = maps.length > 0 && !mine.some((m) => m.receiving && m.enabled)
  const chosen = mine.find((m) => m.enabled) // the top map of theirs that is on: the way to choose one in one press

  useEffect(() => {
    window.addEventListener('focus', reload)
    return () => window.removeEventListener('focus', reload)
  }, [reload])

  useEffect(() => {
    const kept = focusAfter.current
    if (!kept) return
    focusAfter.current = null
    const find = (direction) => document.querySelector(`[data-testid="map-${direction}-${kept.name}"]`)
    const wanted = find(kept.direction)
    ;(wanted?.getAttribute('aria-disabled') === 'true' ? find(kept.direction === 'up' ? 'down' : 'up') : wanted)?.focus()
  }, [maps])

  useEffect(() => { // maps deleted a moment ago, before this page was loaded again, can still be undone
    api('/api/maps/deleted').then((recent) => setDeleted((now) => [...now, ...recent.filter((r) => !now.some((n) => n.id === r.id)).map((r) => ({ ...r, at: Infinity }))])).catch(() => {})
  }, [])
  const newest = deleted[0]?.id
  useEffect(() => {
    if (newest && focusUndo.current) { focusUndo.current = false; undo.current?.focus() }
  }, [newest])
  useEffect(() => {
    const kept = restoredFocus.current
    if (kept && maps.some((m) => m.id === kept)) { restoredFocus.current = null; document.querySelector(`[data-testid="map-switch-${maps.find((m) => m.id === kept).name}"]`)?.focus() }
  }, [maps])

  // `words` is what to say, or a function of what the server answered
  async function change(path, options, words, extra) {
    if (busy) return false
    setBusy(true)
    setProblem('')
    try {
      const result = await api(path, options)
      if (Array.isArray(result)) setAnswered(result)
      reload()
      onChanged(typeof words === 'function' ? words(result) : words, extra)
      return true
    } catch (e) {
      focusAfter.current = null
      setProblem(e.message)
      onChanged('') // what was said before is not true of this: one notice at a time
      return false
    } finally {
      setBusy(false)
    }
  }

  const post = (id, what, body) => ({ path: `/api/maps/${encode(id)}/${what}`, options: { method: 'POST', body } })
  const turn = (map, enabled) => {
    const { path, options } = post(map.id, 'enabled', { enabled })
    return change(path, options, enabled
      ? `${map.name} is on. Its steps are back.`
      : `${map.name} is off. Its steps are hidden here and in the node panel, and kept in your flows.`, { steps: true })
  }
  const receive = (map) => {
    const { path, options } = post(map.id, 'receiving', {})
    return change(path, options, `Lessons are now saved in ${map.name}.`)
  }
  const move = (map, direction) => {
    focusAfter.current = { name: map.name, direction }
    const { path, options } = post(map.id, 'move', { direction })
    return change(path, options, movedWords(map.name, direction))
  }
  const copy = (map) => {
    const { path, options } = post(map.id, 'copy', {})
    return change(path, options, (made) => copiedWords(map.name, made), { steps: true })
  }
  // the file is made here from what the server says the map holds, and saved by the browser; the words say what stayed out
  async function download(map) {
    const { file, left_out: leftOut, filename } = await api(`/api/maps/${encode(map.id)}/export`)
    const url = URL.createObjectURL(new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' }))
    const link = Object.assign(document.createElement('a'), { href: url, download: filename })
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
    return exportedWords(map.name, filename, leftOut)
  }
  async function exportMap(map) {
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      onChanged(await download(map))
    } catch (e) {
      setProblem(e.message)
      onChanged('')
    } finally {
      setBusy(false)
    }
  }
  const ask = (map, place, button) => { opener.current = button; setAsking({ map, place }) }
  const cancel = () => { setAsking(null); opener.current?.focus() }
  async function remove(exportFirst) {
    const { map, place } = asking
    setAsking(null)
    let said = ''
    if (exportFirst) {
      try { said = `${await download(map)} ` } catch (e) { setProblem(e.message); opener.current?.focus(); return }
    }
    focusUndo.current = true
    const done = await change(`/api/maps/${encode(map.id)}`, { method: 'DELETE' }, (left) => `${said}${deletedWords(map, left)}`, { steps: true })
    if (done) setDeleted((now) => [{ id: map.id, name: map.name, steps: map.steps, at: place }, ...now.filter((n) => n.id !== map.id)])
    else { focusUndo.current = false; opener.current?.focus() }
  }
  async function restore(item) {
    restoredFocus.current = item.id
    const done = await change(`/api/maps/${encode(item.id)}/restore`, { method: 'POST' },
      (list) => { const back = list.find((m) => m.id === item.id); return restoredWords(back?.name ?? item.name, back?.receiving) }, { steps: true })
    if (done) setDeleted((now) => now.filter((n) => n.id !== item.id))
    else restoredFocus.current = null
  }
  async function pick(e) {
    const file = e.target.files?.[0]
    e.target.value = '' // so that the same file can be chosen again
    if (!file) return
    const tooBig = fileTooLarge(file.size)
    if (tooBig) { setProblem(tooBig); onChanged(''); return }
    let text
    try { text = await file.text() } catch { setProblem('That file could not be read.'); onChanged(''); return }
    await change('/api/maps/import', { method: 'POST', body: { text } }, importedWords, { steps: true })
  }
  async function create(e) {
    e.preventDefault()
    const typed = name.trim()
    if (await change('/api/maps', { method: 'POST', body: { name: typed } }, typed ? `Added the empty map ${typed}.` : 'Added an empty map.')) setName('')
  }

  const row = (map, position) => (
    <MapRow key={map.id} map={map} first={position === 0} last={position === mine.length - 1}
      onTurn={turn} onReceive={receive} onMove={move} onCopy={copy} onExport={exportMap} onDelete={(button) => ask(map, position, button)} />
  )
  // each undo notice stands where its map was, as Home's do for flows
  const withNotices = () => {
    const out = mine.map(row)
    deleted.forEach((item) => out.splice(Math.min(item.at, out.length), 0, (
      <li key={`undo-${item.id}`} className="undo-notice" data-testid="map-deleted-notice" role="status">
        <span>“{item.name}” was deleted.</span>
        <button className="primary" data-testid="map-undo-delete" ref={item.id === newest ? undo : null} aria-label={`Undo: ${item.name}`}
          aria-disabled={busy || undefined} onClick={() => { if (!busy) restore(item) }}><Icon name="undo" size={20} /> Undo</button>
        <button data-testid="map-dismiss-deleted" aria-label={`Dismiss: ${item.name}`} onClick={() => setDeleted((now) => now.filter((n) => n.id !== item.id))}>Dismiss</button>
      </li>
    )))
    return out
  }

  return (
    <section className="maps" data-testid="maps" aria-labelledby="maps-title">
      <h2 id="maps-title">Maps</h2>
      <p className="muted">A map is a set of steps it has learned. Switch a map off to hide its steps without losing them.</p>
      {problem && (
        <div className="error floating" role="alert" data-testid="error"><span>{problem}</span>
          <button onClick={() => setProblem('')}>Dismiss</button></div>
      )}
      {load.loadError && !maps.length && (
        <div className="error" role="alert" data-testid="load-error">
          <span>The maps could not be loaded. {load.loadError}</span><button onClick={reload}>Try again</button>
        </div>
      )}
      {load.loading && <p className="muted" role="status">Loading the maps…</p>}
      <ul className="maps-list">{base.map((map) => row(map, -1))}</ul>
      <h3 id="own-maps-title">Your maps</h3>
      <p className="muted">Where two of your maps know the same step for the same program, the first one in this list wins. Your maps always win over the default map.</p>
      <ul className="maps-list" aria-labelledby="own-maps-title">{withNotices()}</ul>
      {nowhere && (
        <div className="receiver-missing" role="status" data-testid="no-receiving-map">
          <p><b>Lessons have nowhere to be saved: choose a map to receive them.</b></p>
          <p className="muted">{chosen
            ? `Press Receive lessons here on one of your maps below, or save them in ${chosen.name}.`
            : 'You have no map that is switched on. Create one below, or switch one of yours on.'}</p>
          <div className="map-controls">
            {chosen && <button className="primary" data-testid="receive-in-top" onClick={() => receive(chosen)}>Receive lessons in {chosen.name}</button>}
            <button data-testid="create-to-receive" onClick={() => document.getElementById('map-new-name')?.focus()}>Create a map</button>
          </div>
        </div>
      )}
      <div className="map-import">
        <label htmlFor="map-import-file">Import a map from a file</label>
        <input id="map-import-file" data-testid="map-import-file" type="file" accept=".json,application/json" onChange={pick} />
        <span className="muted">It is added as a new map and nothing you have changes. Its steps read “{NOT_TRIED}” until they have worked here.</span>
      </div>
      <form className="map-new" onSubmit={create}>
        <label htmlFor="map-new-name">Start a new empty map</label>
        <div>
          <input id="map-new-name" data-testid="map-new-name" value={name} maxLength={MAX_NAME} placeholder="Name, for example: Taxes"
            onChange={(e) => setName(e.target.value)} />
          <button type="submit" data-testid="map-new" aria-disabled={busy || undefined}><Icon name="plus" size={20} /> Create map</button>
        </div>
      </form>
      {asking && <DeleteQuestion map={asking.map} onExport={() => remove(true)} onDelete={() => remove(false)} onCancel={cancel} />}
    </section>
  )
}

// The question before a delete. It floats over the screen, so asking moves nothing; Escape and Cancel leave everything as it is.
function DeleteQuestion({ map, onExport, onDelete, onCancel }) {
  const first = useRef(null)
  const panel = useRef(null)
  useEffect(() => first.current?.focus(), [])
  function keys(e) {
    if (e.key === 'Escape') { e.stopPropagation(); onCancel(); return }
    if (e.key !== 'Tab') return
    const buttons = [...panel.current.querySelectorAll('button')]
    const at = buttons.indexOf(document.activeElement)
    const next = buttons[(at + (e.shiftKey ? buttons.length - 1 : 1)) % buttons.length]
    e.preventDefault()
    next.focus()
  }
  return (
    <div className="scrim" onClick={onCancel}>
      <div className="map-question" role="alertdialog" aria-modal="true" aria-labelledby="map-question-title" aria-describedby="map-question-text"
        ref={panel} onClick={(e) => e.stopPropagation()} onKeyDown={keys}>
        <h2 id="map-question-title">Delete {map.name}?</h2>
        <p id="map-question-text">Its steps leave Knowledge and the node panel, and your flows keep their nodes. You can undo this for 10 minutes. Export it first to keep a copy.</p>
        <div className="map-question-buttons">
          <button className="primary" ref={first} onClick={onExport}>Export first</button>
          <button className="quiet-danger" onClick={onDelete}>Delete anyway</button>
          <button onClick={onCancel}>Cancel</button>
        </div>
      </div>
    </div>
  )
}

function MapRow({ map, first, last, onTurn, onReceive, onMove, onCopy, onExport, onDelete }) {
  const isDefault = map.origin === 'default'
  const id = `map-name-${map.id}`
  const press = (action) => (e) => { if (e.currentTarget.getAttribute('aria-disabled') !== 'true') action() }
  return (
    <li className="map-row" data-testid={`map-row-${map.name}`}>
      <div className="map-main app-words">
        <b id={id}>{map.name}</b>
        <span className="muted">{mapWords(map)}</span>
        {isDefault && (
          <span className="muted">
            It ships with Mutehand and is always the lowest. It cannot be deleted and lessons cannot be saved in it: copy it to change it.
          </span>
        )}
      </div>
      <div className="map-controls">
        <label className="map-switch">
          <input type="checkbox" role="switch" data-testid={`map-switch-${map.name}`} checked={map.enabled} aria-labelledby={id}
            onChange={(e) => onTurn(map, e.target.checked)} />
          <span aria-hidden="true">{map.enabled ? 'On' : 'Off'}</span>
        </label>
        {/* one slot, one height: the marker takes the place of the button, so no row changes size when lessons go elsewhere */}
        {map.receiving && <span className="map-badge tone-ok" data-testid={`receiving-${map.name}`}><Icon name="checkcircle" size={18} /> {map.enabled ? 'Receives lessons' : 'Receives lessons, but is off'}</span>}
        {!isDefault && !map.receiving && (map.enabled
          ? <button data-testid={`map-receive-${map.name}`} aria-label={`Receive lessons here: ${map.name}`} onClick={() => onReceive(map)}>Receive lessons here</button>
          : <span className="muted map-why">Switch it on to receive lessons.</span>)}
        {!isDefault && (
          <>
            <button data-testid={`map-up-${map.name}`} aria-disabled={first || undefined} aria-label={`Move up: ${map.name}`}
              onClick={press(() => onMove(map, 'up'))}><Icon name="chevronup" size={20} /> Move up</button>
            <button data-testid={`map-down-${map.name}`} aria-disabled={last || undefined} aria-label={`Move down: ${map.name}`}
              onClick={press(() => onMove(map, 'down'))}><span className="flip"><Icon name="chevronup" size={20} /></span> Move down</button>
          </>
        )}
        <button data-testid={`map-copy-${map.name}`} aria-label={`Copy: ${map.name}`} onClick={() => onCopy(map)}><Icon name="copy" size={20} /> Copy</button>
        <button data-testid={`map-export-${map.name}`} aria-label={`Export: ${map.name}`} onClick={() => onExport(map)}>Export</button>
        {!isDefault && (
          <button className="quiet-danger" data-testid={`map-delete-${map.name}`} aria-label={`Delete: ${map.name}`} onClick={(e) => onDelete(e.currentTarget)}>
            <Icon name="trash" size={20} /> Delete
          </button>
        )}
      </div>
    </li>
  )
}
