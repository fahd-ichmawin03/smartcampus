import React, { useEffect, useRef, useState } from 'react'
import { portalError, portalRequest } from './usePortal'

export const kinds = ['Cours', 'Examen', 'Événement']
export const audiences = ['Campus', 'Étudiant', 'Agent administratif', 'Administrateur', 'Privé']

export default function AgendaEditor({ token, item, day, close, saved }) {
  const dialog = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    dialog.current.showModal()
  }, [])

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    if (body.ends_at <= body.starts_at) {
      setError('La fin doit être postérieure au début.')
      return
    }
    setError('')
    setBusy(true)
    try {
      if (item.id) await portalRequest(token, 'agenda/' + item.id, 'PUT', { ...body, version: item.version })
      else await portalRequest(token, 'agenda', 'POST', body)
      dialog.current.close()
      saved(body.starts_at.slice(0, 10), item.id ? 'Événement modifié.' : 'Événement ajouté.')
    } catch (e) {
      setError(portalError(e))
      setBusy(false)
    }
  }

  return <dialog ref={dialog} className="agenda-editor" aria-labelledby="event-title"
    onClose={close} onCancel={event => { if (busy) event.preventDefault() }}>
    <h2 id="event-title">{item.id ? 'Modifier l’événement' : 'Nouvel événement'}</h2>
    <p className="muted">Démonstration · Heure de Casablanca</p>
    <form onSubmit={submit}>
      <label>Titre<input required name="title" maxLength="160" defaultValue={item.title} /></label>
      <label>Lieu<input required name="location" maxLength="160" defaultValue={item.location} /></label>
      <div className="agenda-fields">
        <label>Type<select name="kind" defaultValue={item.kind ?? 'Événement'}>
          {kinds.map(kind => <option key={kind}>{kind}</option>)}
        </select></label>
        <label>Audience<select name="audience" defaultValue={item.audience ?? 'Privé'}>
          {audiences.map(a => <option key={a}>{a}</option>)}
        </select></label>
        <label>Début<input type="datetime-local" name="starts_at" required
          defaultValue={item.starts_at?.slice(0, 16) ?? day + 'T09:00'} /></label>
        <label>Fin<input type="datetime-local" name="ends_at" required
          defaultValue={item.ends_at?.slice(0, 16) ?? day + 'T10:00'} /></label>
      </div>
      <p className="muted">« Privé » réserve l’événement à votre compte. « Campus » le rend visible à tous les comptes.</p>
      {error && <p role="alert">{error}</p>}
      <div className="actions">
        <button disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button>
        <button type="button" className="secondary" disabled={busy} onClick={() => dialog.current.close()}>Annuler</button>
      </div>
    </form>
  </dialog>
}
