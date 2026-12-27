import React, { useState } from 'react'
import { CalendarDays, DoorOpen } from 'lucide-react'
import { campusToday, labelFor, shift } from '../agendaDates'
import { usePortal } from '../usePortal'
import '../rooms.css'

export const path = '/salles'
export const label = 'Salles et réservations'
export const order = 65

const campusDate = value => new Date(value).toLocaleString('fr-FR', {
  timeZone: 'Africa/Casablanca', dateStyle: 'short', timeStyle: 'short',
})

function Schedule({ token, user, day, start, end, attendees }) {
  const slot = { starts_at: day + 'T' + start, ends_at: day + 'T' + end }
  const { data, run, busy, feedback } = usePortal(token, async api => {
    const [rooms, bookings] = await Promise.all([
      api('rooms/availability', 'POST', slot), api('rooms/bookings?day=' + day),
    ])
    return { rooms, bookings }
  })

  function change(id, action) {
    run(async api => {
      const result = await api('rooms/bookings/' + id + '/' + action, 'POST')
      return 'Réservation ' + result.status.toLocaleLowerCase('fr') + '.'
    })
  }

  function reserve(room) {
    run(async api => {
      await api('rooms/bookings', 'POST', { ...slot, room_id: room.id, attendees })
      return 'Demande enregistrée pour ' + room.name + '.'
    })
  }

  function addRoom(event) {
    event.preventDefault()
    const form = event.currentTarget
    const body = Object.fromEntries(new FormData(form))
    run(async api => {
      await api('rooms', 'POST', { ...body, capacity: Number(body.capacity) })
      form.reset()
      return 'Salle ajoutée au catalogue.'
    })
  }

  return <>
    {feedback}
    {data && <>
      <section aria-labelledby="room-list"><h2 id="room-list">Disponibilités de {start} à {end}</h2>
        {!data.rooms.length && <p>Aucune salle enregistrée.</p>}
        <div className="room-grid">{data.rooms.map(room => <article className="panel" key={room.id}>
          <DoorOpen aria-hidden="true" /><h3>{room.name}</h3>
          <dl><dt>Capacité</dt><dd>{room.capacity} places</dd>
            <dt>Équipements</dt><dd>{room.equipment}</dd>
            <dt>Accessibilité</dt><dd>{room.accessibility}</dd></dl>
          <button disabled={busy || !room.available || attendees > room.capacity}
            aria-label={(room.available && attendees <= room.capacity ? 'Demander la salle ' : 'Réservation indisponible pour ') + room.name} onClick={() => reserve(room)}>
            {!room.available ? 'Créneau occupé' : attendees > room.capacity ? 'Capacité insuffisante' : 'Demander la salle'}
          </button>
        </article>)}</div>
      </section>
      <section aria-labelledby="room-calendar"><h2 id="room-calendar"><CalendarDays aria-hidden="true" /> Calendrier du {labelFor(day)}</h2>
        {!data.bookings.length && <p>Aucune réservation à afficher ce jour.</p>}
        {data.bookings.map(b => <article className="panel room-entry" key={b.id}>
          <h3>{b.name} · n°{b.id}</h3><p>{campusDate(b.starts_at)} — {campusDate(b.ends_at)}</p>
          <p>{b.attendees} participant(s) · <strong>{b.status}</strong></p>
          <details><summary>Historique</summary><ol>{b.history.map((h, index) =>
            <li key={index}>{campusDate(h.at)} · {h.status}</li>)}</ol></details>
          <div className="room-actions">
            {b.can_confirm && b.status === 'Demandée' && <button disabled={busy} onClick={() => change(b.id, 'confirm')}>Confirmer</button>}
            {b.status !== 'Annulée' && <button className="secondary" disabled={busy} onClick={() => change(b.id, 'cancel')}>Annuler la réservation</button>}
          </div>
        </article>)}
      </section>
      {user.role === 'Administrateur' && <details className="panel"><summary>Ajouter une salle</summary>
        <form className="room-fields" onSubmit={addRoom}>
          <label>Nom<input required name="name" maxLength="200" /></label>
          <label>Capacité<input required name="capacity" type="number" min="1" max="2147483647" /></label>
          <label>Équipements<input required name="equipment" maxLength="200" /></label>
          <label>Accessibilité<input required name="accessibility" maxLength="200" /></label>
          <button disabled={busy}>Ajouter la salle</button>
        </form></details>}
    </>}
  </>
}

export default function Rooms({ token, user }) {
  const [filters, setFilters] = useState(() => ({ day: campusToday(), start: '09:00', end: '10:00', attendees: 1 }))
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState('')
  function search(event) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    if (values.end <= values.start) {
      setError('La fin doit suivre le début.')
      return
    }
    setError('')
    setEditing(false)
    setFilters({ ...values, attendees: Number(values.attendees) })
  }

  return <div className="room-page"><h1>Salles et réservations</h1>
    <form key={filters.day} onChange={() => setEditing(true)} className="panel room-fields" onSubmit={search}>
      <label>Date<input type="date" required name="day" defaultValue={filters.day} /></label>
      <label>Début (Casablanca)<input type="time" required name="start" defaultValue={filters.start} /></label>
      <label>Fin (Casablanca)<input type="time" required name="end" defaultValue={filters.end} /></label>
      <label>Participants<input type="number" required name="attendees" min="1" max="2147483647" defaultValue={filters.attendees} /></label>
      <button>Afficher le créneau</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <div className="room-actions">
      {[-1, 1].map(n => <button className="secondary" key={n} onClick={() => {
        setError('')
        setEditing(false)
        setFilters({ ...filters, day: shift(filters.day, n) })
      }}>{n < 0 ? 'Jour précédent' : 'Jour suivant'}</button>)}
    </div>
    {editing ? <p role="status">Affichez le créneau pour consulter les disponibilités.</p> : <Schedule key={JSON.stringify(filters)} token={token} user={user} {...filters} />}
  </div>
}
