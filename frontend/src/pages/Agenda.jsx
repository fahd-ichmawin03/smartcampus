import React, { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, Download, MapPin, Pencil, Plus, RefreshCw, SlidersHorizontal } from 'lucide-react'
import { portalError, portalRequest } from '../usePortal'
import AgendaEditor, { audiences, kinds } from '../AgendaEditor'
import { campusToday, labelFor, mondayOffset, moveMonth, onDay, periodFor, shift } from '../agendaDates'
import '../agenda.css'

export const path = '/agenda'
export const label = 'Agenda'
export const order = 4

function Month({ days, events, selected, select }) {
  const today = campusToday()
  return <div className="month">
    {['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'].map(name => <strong key={name}>{name}</strong>)}
    {days.map((day, index) => {
      const items = onDay(events, day)
      const count = items.length
      return <button key={day} style={index === 0 ? { gridColumnStart: mondayOffset(day) + 1 } : undefined}
        aria-label={labelFor(day) + ', ' + count + (count === 1 ? ' événement' : ' événements')}
        aria-pressed={day === selected} aria-current={day === today ? 'date' : undefined} onClick={() => select(day)}>
        <span>{Number(day.slice(-2))}</span>
        <span className="dots" aria-hidden>
          {items.slice(0, 3).map(item => <i key={item.id} data-kind={item.kind} />)}
          {count > 3 && '+'}
        </span>
      </button>
    })}
  </div>
}

function EventList({ items, edit }) {
  return items.map(item => {
    const start = item.starts_at.slice(0, 10)
    const end = item.ends_at.slice(0, 10)
    const short = { day: 'numeric', month: 'short' }
    return <div key={item.id} className="agenda-item" data-kind={item.kind}>
      <div className="row">
        <strong>{item.kind}</strong>
        <span className="muted">{item.audience}</span>
      </div>
      <h3>{item.title}</h3>
      <div>
        <time dateTime={item.starts_at}>{start !== end && labelFor(start, short) + ' '}{item.starts_at.slice(11, 16)}</time>
        {' – '}
        <time dateTime={item.ends_at}>{start !== end && labelFor(end, short) + ' '}{item.ends_at.slice(11, 16)}</time>
      </div>
      <div className="row">
        <span className="venue"><MapPin size={16} aria-hidden />{item.location}</span>
        {item.editable && <button className="secondary" aria-label={'Modifier ' + item.title} onClick={() => edit(item)}>
          <Pencil size={15} aria-hidden />Modifier
        </button>}
      </div>
    </div>
  })
}

function Schedule({ events, days, view, selected, select, edit }) {
  if (view === 'Mois') {
    const items = onDay(events, selected)
    return <div className="month-view">
      <div>
        <Month days={days} events={events} selected={selected} select={select} />
        <div className="legend">{kinds.map(kind => <span key={kind}><i data-kind={kind} />{kind}</span>)}</div>
      </div>
      <section aria-live="polite">
        <h2>{labelFor(selected)}</h2>
        {!items.length && <p className="muted">Aucun événement ce jour.</p>}
        <EventList items={items} edit={edit} />
      </section>
    </div>
  }
  return days.map((day, index) => {
    const items = onDay(events, day).filter(item => view === 'Semaine' || index === 0 || item.starts_at.startsWith(day))
    if (view === 'Liste' && !items.length) return null
    return <section key={day} className="agenda-day">
      <h2>{labelFor(day)}</h2>
      <div>
        {!items.length && <p className="muted">Aucun événement</p>}
        <EventList items={items} edit={edit} />
      </div>
    </section>
  })
}

export default function Agenda({ token, user }) {
  const [view, setView] = useState('Mois')
  const [day, select] = useState(campusToday)
  const [showFilters, toggleFilters] = useState(false)
  const [q, search] = useState('')
  const [kind, setKind] = useState('')
  const [audience, setAudience] = useState('')
  const [editor, edit] = useState(null)
  const [result, setResult] = useState(null)
  const [message, setMessage] = useState('')
  const [downloadError, setDownloadError] = useState('')
  const [exporting, setExporting] = useState(false)
  const [revision, refresh] = useState(0)
  const isAdmin = user.role === 'Administrateur'
  const filterAudiences = isAdmin ? audiences : ['Campus', user.role]
  const weekly = view === 'Semaine'
  const { start, end, days } = periodFor(day, weekly)
  const params = new URLSearchParams({ start, end })
  if (kind) params.set('kind', kind)
  if (audience) params.set('audience', audience)
  if (q.trim()) params.set('q', q.trim())
  const query = params.toString()
  const key = revision + ':' + query
  const current = result?.key === key ? result : null
  const events = current?.events

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const data = await portalRequest(token, 'agenda?' + query, 'GET', undefined, controller.signal)
        if (!controller.signal.aborted) setResult({ key, events: data.events })
      } catch (e) {
        if (!controller.signal.aborted) setResult({ key, error: portalError(e) })
      }
    }, 180)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [token, key, query])

  function resetFilters() {
    search('')
    setKind('')
    setAudience('')
  }

  function move(direction) {
    setMessage('')
    setDownloadError('')
    select(weekly ? shift(day, direction * 7) : moveMonth(day, direction))
  }

  async function download() {
    setDownloadError('')
    setExporting(true)
    try {
      const file = await portalRequest(token, 'agenda/export.ics?' + query)
      const link = document.createElement('a')
      link.href = URL.createObjectURL(file)
      link.download = 'smartcampus-demo-' + start + '.ics'
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    } catch (e) { setDownloadError(portalError(e)) }
    finally { setExporting(false) }
  }

  const period = weekly
    ? labelFor(start, { day: 'numeric', month: 'short' }) + ' – ' + labelFor(days[6], { dateStyle: 'medium' })
    : labelFor(start, { month: 'long', year: 'numeric' })

  return <div className="agenda">
    <div className="row">
      <h1>Agenda du campus</h1>
      <button className="secondary" disabled={exporting || !events?.length} onClick={download}>
        <Download size={18} aria-hidden />Exporter en ICS
      </button>
      {isAdmin && <button onClick={() => edit({})}>
        <Plus size={18} aria-hidden />Ajouter un événement
      </button>}
    </div>
    <p className="agenda-note">Heure de Casablanca · Africa/Casablanca</p>
    <div className="panel">
      <div className="row">
        <div className="view-switch" role="group" aria-label="Vue de l’agenda">
          {['Mois', 'Semaine', 'Liste'].map(name => <button key={name} aria-pressed={view === name}
            onClick={() => setView(name)}>{name}</button>)}
        </div>
        <button className="secondary" onClick={() => select(campusToday())}>Aujourd’hui</button>
        <button className="secondary filter-toggle" aria-controls="agenda-filters" aria-expanded={showFilters}
          onClick={() => toggleFilters(!showFilters)}><SlidersHorizontal size={16} aria-hidden />Filtres</button>
        <button className="secondary" aria-label="Actualiser l’agenda" onClick={() => refresh(n => n + 1)}>
          <RefreshCw size={17} aria-hidden />
        </button>
      </div>
      <div className="agenda-fields" id="agenda-filters" data-open={showFilters}>
        <label>Rechercher<input type="search" placeholder="Titre ou lieu" maxLength="160" value={q}
          onChange={event => search(event.target.value)} /></label>
        <label>Type<select value={kind} onChange={event => setKind(event.target.value)}>
          <option value="">Tous les types</option>
          {kinds.map(k => <option key={k}>{k}</option>)}
        </select></label>
        <label>Audience<select value={audience} onChange={event => setAudience(event.target.value)}>
          <option value="">Toutes les audiences</option>
          {filterAudiences.map(a => <option key={a}>{a}</option>)}
        </select></label>
      </div>
      <div className="period">
        <button className="secondary" aria-label="Période précédente" onClick={() => move(-1)}><ChevronLeft aria-hidden /></button>
        <h2 aria-live="polite">{period}</h2>
        <button className="secondary" aria-label="Période suivante" onClick={() => move(1)}><ChevronRight aria-hidden /></button>
      </div>
      {message && <p role="status">{message}</p>}
      {downloadError && <p role="alert">{downloadError}</p>}
      {!current && <p role="status" className="loading">Chargement de l’agenda…</p>}
      {current?.error && <p role="alert">{current.error}</p>}
      {events && <div className="row agenda-count">
        <span aria-live="polite">{events.length === 0 ? 'Aucun événement sur cette période.' :
          events.length + (events.length === 1 ? ' événement' : ' événements')}</span>
        {(q || kind || audience) && <button className="secondary" onClick={resetFilters}>Effacer les filtres</button>}
      </div>}
      {events && <Schedule events={events} days={days} view={view} selected={day} select={select} edit={edit} />}
    </div>
    <p className="agenda-note">Cet agenda contient des événements de démonstration.</p>
    {editor && <AgendaEditor token={token} item={editor} day={day} close={() => edit(null)}
      saved={(date, text) => {
        select(date)
        resetFilters()
        setMessage(text)
        refresh(n => n + 1)
      }} />}
  </div>
}
