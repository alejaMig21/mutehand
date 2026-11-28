import { useEffect, useRef, useState } from 'react'
import { api, encode } from './api.js'
import { Icon } from './icons.jsx'
import { mapWords, movedWords } from './knowledge.js'
import { useLoad } from './useLoad.js'

const MAX_NAME = 60

// The maps of knowledge: the default map that ships with the app, then the person's own, the first of them winning when two
// know the same step for the same program. Each can be switched on or off; one of the person's receives what the tutor
// teaches; they can be reordered, started empty or copied. `onChanged(words, {steps})` tells the screen what was done, and
// whether the steps it lists may have changed.
export default function Maps({ onChanged }) {
  const load = useLoad('/api/maps', { keep: true })
  const { reload } = load
  const [problem, setProblem] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const focusAfter = useRef(null) // a moved map keeps the focus on its own button, wherever the list put it

  // what the server answered to the last change, shown at once; the list read again takes over from it
  const [answered, setAnswered] = useState(null)
  useEffect(() => setAnswered(null), [load.data])
  const maps = answered ?? (Array.isArray(load.data) ? load.data : [])
  const base = maps.filter((m) => m.origin === 'default')
  const mine = maps.filter((m) => m.origin !== 'default')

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

  async function change(path, options, words, extra) {
    if (busy) return false
    setBusy(true)
    setProblem('')
    try {
      const result = await api(path, options)
      if (Array.isArray(result)) setAnswered(result)
      reload()
      onChanged(words, extra)
      return true
    } catch (e) {
      focusAfter.current = null
      setProblem(e.message)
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
    return change(path, options, `Copied ${map.name}. New lessons are saved in the copy.`, { steps: true })
  }
  async function create(e) {
    e.preventDefault()
    const typed = name.trim()
    if (await change('/api/maps', { method: 'POST', body: { name: typed } }, typed ? `Added the empty map ${typed}.` : 'Added an empty map.')) setName('')
  }

  const row = (map, position) => (
    <MapRow key={map.id} map={map} first={position === 0} last={position === mine.length - 1}
      onTurn={turn} onReceive={receive} onMove={move} onCopy={copy} />
  )

  return (
    <section className="maps" data-testid="maps" aria-labelledby="maps-title">
      <h2 id="maps-title">Maps</h2>
      <p className="muted">A map is a set of steps it has learned. Switch a map off to hide its steps without losing them.</p>
      {problem && <p className="error" role="alert" data-testid="error">{problem}</p>}
      {load.loadError && !maps.length && (
        <div className="error" role="alert" data-testid="load-error">
          <span>The maps could not be loaded. {load.loadError}</span><button onClick={reload}>Try again</button>
        </div>
      )}
      {load.loading && <p className="muted" role="status">Loading the maps…</p>}
      <ul className="maps-list">{base.map((map) => row(map, -1))}</ul>
      <h3 id="own-maps-title">Your maps</h3>
      <p className="muted">Where two of your maps know the same step for the same program, the first one in this list wins. Your maps always win over the default map.</p>
      <ul className="maps-list" aria-labelledby="own-maps-title">{mine.map(row)}</ul>
      <form className="map-new" onSubmit={create}>
        <label htmlFor="map-new-name">Start a new empty map</label>
        <div>
          <input id="map-new-name" data-testid="map-new-name" value={name} maxLength={MAX_NAME} placeholder="Name, for example: Taxes"
            onChange={(e) => setName(e.target.value)} />
          <button type="submit" data-testid="map-new" aria-disabled={busy || undefined}><Icon name="plus" size={20} /> Create map</button>
        </div>
      </form>
    </section>
  )
}

function MapRow({ map, first, last, onTurn, onReceive, onMove, onCopy }) {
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
        {/* import, export and delete join these buttons (ticket 05) */}
      </div>
    </li>
  )
}
