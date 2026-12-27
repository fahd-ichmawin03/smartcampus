import React, { useState } from 'react'
import { Bell, Check, CheckCheck, Files, Megaphone, RefreshCw } from 'lucide-react'
import { CampusTime } from '../Search'
import '../notifications.css'

export const path = '/notifications'
export const label = 'Notifications'
export const order = 3

const filters = [['all', 'Toutes'], ['unread', 'Non lues'], ['read', 'Lues']]
const icons = { request: Files, announcement: Megaphone, info: Bell }

function Notice({ item, agent, busy, refresh, openPage }) {
  const Icon = icons[item.kind] || Bell
  const request = item.request_id != null
  const announcement = item.announcement_id != null
  const summary = request ? item.message.replace(item.reference, 'DEM-…' + item.reference.slice(-8)) : ''
  const heading = request ? item.request_type : announcement ? item.announcement_title : item.message
  const link = request ? (agent ? '/traitement' : '/demandes') + '?id=' + item.request_id :
    announcement ? '/annonces?id=' + item.announcement_id : null

  async function openNotice(event) {
    if (item.read_at) return
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button === 1) {
      refresh(item.id)
      return
    }
    event.preventDefault()
    if (await refresh(item.id, { opening: true })) openPage(link)
  }

  return <article className="notice" data-unread={!item.read_at}>
    <span className="notice-icon" data-kind={item.kind}><Icon size={22} aria-hidden /></span>
    <div className="notice-body">
      <div className="notice-meta">
        <span>{request ? 'Demande' : announcement ? 'Annonce' : 'Information'}</span>
        <CampusTime value={item.created_at} />
        <span className="notice-state">{item.read_at ? 'Lue' : 'Non lue'}</span>
      </div>
      <h2>{heading}</h2>
      {request && <p className="muted" title={item.message}>
        <span aria-hidden>{summary}</span><span className="notice-sr">{item.message}</span>
      </p>}
      {(link || !item.read_at) && <div className="notice-actions">
        {link && <a className="notice-primary" href={link} onClick={openNotice}
          onAuxClick={event => { if (event.button === 1) openNotice(event) }}>{request ? 'Ouvrir le dossier' : 'Voir l’annonce'}
          <span className="notice-sr"> · {heading}</span></a>}
        {!item.read_at && <button className={link ? 'notice-read' : 'notice-primary'} disabled={busy} onClick={() => refresh(item.id)}>
          <Check aria-hidden size={17} />Marquer comme lue<span className="notice-sr"> · {heading}</span>
        </button>}
      </div>}
    </div>
  </article>
}

export default function Notifications({ notices, user, openPage }) {
  const { items, busy, error, message, refresh, unread } = notices
  const [state, setState] = useState('all')
  const [kind, setKind] = useState('')
  const matching = items?.filter(item => !kind || item.kind === kind)
  const visible = matching?.filter(item => state === 'all' || (state === 'read') === !!item.read_at)
  const matchingUnread = matching?.filter(item => !item.read_at).length

  return <div className="notices">
    <div className="row">
      <h1>Notifications</h1>
      <button className="secondary" disabled={busy} onClick={() => refresh()}>
        <RefreshCw size={17} aria-hidden />Actualiser
      </button>
    </div>
    <div className="notice-toolbar">
      <div role="group" aria-label="État de lecture">
        {filters.map(([key, title]) => <button key={key} aria-pressed={state === key}
          onClick={() => setState(key)}>{title}
          {key === 'unread' && items && <span className="nav-count">{matchingUnread}</span>}
        </button>)}
      </div>
      <select aria-label="Type de notification" value={kind} onChange={e => setKind(e.target.value)}>
        <option value="">Tous les types</option>
        <option value="request">Demandes</option>
        <option value="announcement">Annonces</option>
        <option value="info">Informations</option>
      </select>
    </div>
    {error && <p role="alert">{error}</p>}
    {busy && !items && <p className="loading" role="status">Chargement des notifications…</p>}
    {items && <>
      <div className="row notice-summary">
        <span className="muted" aria-live="polite">
          {visible.length} notification{visible.length === 1 ? '' : 's'}
          <span className="notice-sr"> · {unread} non lue{unread === 1 ? '' : 's'} au total. {message}</span>
        </span>
        <button disabled={busy || !unread} onClick={() => refresh('all')}>
          <CheckCheck size={19} aria-hidden />Tout marquer comme lu
        </button>
      </div>
      {kind && matchingUnread < unread && <p className="muted notice-hint">
        « Tout marquer comme lu » inclut aussi les notifications des autres types.
      </p>}
      {!visible.length ? <div className="empty">
        {!items.length ? 'Vous n’avez aucune notification.' :
          state === 'unread' && !unread ? 'Toutes vos notifications ont été lues.' :
            'Aucune notification ne correspond à ces filtres.'}
        {items.length > 0 && <button className="secondary" onClick={() => { setState('all'); setKind('') }}>
          Voir toutes les notifications
        </button>}
      </div> : <div className="notice-list" aria-busy={busy}>
        {visible.map(item => <Notice key={item.id} item={item} busy={busy}
          agent={user.role === 'Agent administratif'} refresh={refresh} openPage={openPage} />)}
      </div>}
    </>}
  </div>
}
