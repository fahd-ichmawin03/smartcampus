import React, { useState } from 'react'
import { dateTime, usePortal } from './usePortal'
import Attachments, { PendingFiles } from './Attachments'

function Submission({ types, policy, busy, run, select, clearError }) {
  const [files, setFiles] = useState([])
  const [fileError, setFileError] = useState('')
  if (!types.length) return <p>Aucun type de demande actif.</p>
  function submit(event) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    if (files.length) {
      fields.append('file_count', String(files.length))
      files.forEach(file => fields.append('files', file))
    }
    run(async api => {
      const created = files.length
        ? await api('requests/with-attachments', 'POST', fields)
        : await api('requests', 'POST', Object.fromEntries(fields))
      setFiles([])
      form.reset()
      form.closest('details').open = false
      select(await api('requests/' + created.id))
      return 'Demande soumise · ' + created.reference
    })
  }
  return <details className="panel">
    <summary>Déposer une demande</summary>
    <form onSubmit={submit}>
      <label>Type de demande
        <select name="type_code" disabled={busy} required>
          {types.map(type => <option key={type.code} value={type.code}>{type.label}</option>)}
        </select>
      </label>
      <label>Description<textarea name="description" rows="4" disabled={busy} required maxLength="5000" /></label>
      <PendingFiles policy={policy} files={files} busy={busy}
        change={next => { clearError(); setFiles(next) }}
        error={fileError} setError={setFileError} />
      <button disabled={busy || !!fileError}>Soumettre ma demande</button>
    </form>
  </details>
}

function Actions({ item, agent, busy, onAction }) {
  const [action, setAction] = useState('complete')
  const reply = !agent && item.status === 'En attente de précision'
  if (agent && item.status === 'Soumise') {
    return <button disabled={busy} onClick={() => onAction('start')}>Prendre en charge</button>
  }
  if (!reply && !(agent && item.status === 'En cours')) return null
  const required = reply || action !== 'complete'
  const caption = reply ? 'Votre réponse' : {
    clarify: 'Question à l’étudiant', reject: 'Motif du rejet', complete: 'Commentaire facultatif',
  }[action]
  return <form onSubmit={event => {
    event.preventDefault()
    onAction(reply ? 'reply' : action, new FormData(event.currentTarget).get('comment').trim() || null)
  }}>
    {!reply && <label>Décision
      <select value={action} onChange={event => setAction(event.target.value)}>
        <option value="complete">Compléter la demande</option>
        <option value="clarify">Demander une précision</option>
        <option value="reject">Rejeter la demande</option>
      </select>
    </label>}
    <label>{caption}
      <textarea key={action} name="comment" rows="3" required={required} maxLength="5000" />
    </label>
    <button disabled={busy} className={!reply && action === 'reject' ? 'danger' : ''}>
      {reply ? 'Envoyer ma réponse' : 'Confirmer la décision'}
    </button>
  </form>
}

export default function RequestList({ token, agent = false }) {
  const base = agent ? 'agent/requests' : 'requests'
  const [selected, select] = useState(null)
  const { data, busy, run, feedback, clearError } = usePortal(token, async api => {
    const [items, types, policy] = await Promise.all([
      api(base), agent ? [] : api('requests/types'), agent ? null : api('requests/attachments/policy'),
    ])
    return { items, types, policy }
  })

  function show(item) {
    select(null)
    if (selected?.id !== item.id) run(async api => {
      select(await api(base + '/' + item.id))
    })
  }

  function update(action, comment) {
    run(async api => {
      const path = base + '/' + selected.id + (agent ? '/actions' : '/reply')
      const payload = { version: selected.version, comment }
      if (agent) payload.action = action
      const result = await api(path, 'POST', payload)
      select(result)
      return 'Demande mise à jour · ' + result.status
    })
  }

  return <>
    <div className="row">
      <h1>{agent ? 'Traitement des demandes' : 'Mes demandes'}</h1>
      <button className="secondary" disabled={busy} onClick={() => { select(null); run() }}>Actualiser</button>
    </div>
    {feedback}
    {data && !agent && <Submission types={data.types} policy={data.policy} busy={busy}
      run={run} select={select} clearError={clearError} />}
    {data && !data.items.length && <p className="empty">{agent ? 'Aucune demande pour vos habilitations.' : 'Aucune demande déposée.'}</p>}
    {data?.items.map(item => <article key={item.id}>
      <div className="row">
        <div>
          <h2>{item.label}</h2>
          <div className="muted">{item.reference} · {dateTime(item.created_at)}</div>
          {agent && <div>{item.student}</div>}
        </div>
        <span className="badge" data-state={item.status}>{item.status}</span>
        <button className="secondary" aria-expanded={selected?.id === item.id}
          disabled={busy} onClick={() => show(item)}>{selected?.id === item.id ? 'Fermer' : 'Consulter'}</button>
      </div>
      {selected?.id === item.id && <>
        <p className="copy">{selected.description}</p>
        <Attachments key={selected.version} token={token} requestId={item.id} agent={agent} />
        <h3>Historique</h3>
        <ol className="timeline">
          {selected.history.map(event => <li key={event.version}>
            <strong>{event.status}</strong> · {event.actor_role} · <time>{dateTime(event.occurred_at)}</time>
            {event.comment && <p className="copy">{event.comment}</p>}
          </li>)}
        </ol>
        <Actions key={selected.version} item={selected} agent={agent} busy={busy} onAction={update} />
      </>}
    </article>)}
  </>
}
