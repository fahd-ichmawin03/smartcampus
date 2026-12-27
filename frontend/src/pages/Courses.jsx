import React, { useEffect, useRef, useState } from 'react'
import { BookOpen, ExternalLink, FileText, Plus, RefreshCw, Users } from 'lucide-react'
import { dateTime, portalError, portalRequest, usePortal } from '../usePortal'
import '../courses.css'

export const path = '/cours'
export const label = 'Cours et groupes'
export const order = 2
export const roles = ['Étudiant', 'Enseignant', 'Administrateur']

function Editor({ token, group, close, saved }) {
  const dialog = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { dialog.current.showModal() }, [])

  async function submit(event) {
    event.preventDefault()
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    if (!fields.url) delete fields.url
    setBusy(true)
    setError('')
    try {
      const route = group ? 'groups/' + group.id + '/resources' : 'admin/groups'
      const result = await portalRequest(token, route, 'POST', fields)
      dialog.current.close()
      saved(result.id)
    } catch (e) {
      setError(portalError(e))
      setBusy(false)
    }
  }

  return <dialog className="course-editor" ref={dialog} aria-labelledby="editor-heading"
    onClose={close} onCancel={event => { if (busy) event.preventDefault() }}>
    <h2 id="editor-heading">{group ? 'Nouvelle ressource' : 'Nouveau groupe'}</h2>
    <form onSubmit={submit}>
      {group ? <>
        <p>Publication pour <strong>{group.course} · {group.name}</strong></p>
        <label>Titre<input name="title" required maxLength="160" /></label>
        <label>Contenu<textarea name="body" rows="5" required maxLength="5000" /></label>
        <label>Lien HTTPS (facultatif)<input name="url" type="url" pattern="https://.+" maxLength="2083"
          placeholder="https://" aria-describedby="link-help" /></label>
        <p id="link-help" className="muted">Vérifiez les droits de partage du document sur le site externe.</p>
      </> : <>
        <label>Cours<input name="course" required maxLength="120" /></label>
        <label>Groupe<input name="name" required maxLength="80" /></label>
      </>}
      {error && <p role="alert">{error}</p>}
      <div className="actions">
        <button disabled={busy}>{group ? 'Publier' : 'Créer le groupe'}</button>
        <button className="secondary" type="button" disabled={busy} onClick={() => dialog.current.close()}>Annuler</button>
      </div>
    </form>
  </dialog>
}

function Members({ group, accounts, busy, run }) {
  const [search, setSearch] = useState('')
  const visible = accounts.filter(account => account.is_active &&
    ['Étudiant', 'Enseignant'].includes(account.role) &&
    account.email.toLowerCase().includes(search.trim().toLowerCase()))

  function change(account, checked) {
    run(async api => {
      await api('admin/groups/' + group.id + '/members/' + account.id, checked ? 'PUT' : 'DELETE')
      return account.email + (checked ? ' ajouté au groupe.' : ' retiré du groupe.')
    })
  }

  return <div className="panel course-members">
    <label>Rechercher un compte<input type="search" placeholder="Adresse e-mail"
      value={search} onChange={event => setSearch(event.target.value)} /></label>
    <p className="muted">Chaque sélection est enregistrée immédiatement pour ce groupe.</p>
    {['Enseignant', 'Étudiant'].map(role => <fieldset key={role} disabled={busy}>
      <legend>{role}s</legend>
      {!visible.some(account => account.role === role) && <p className="muted">Aucun compte trouvé.</p>}
      {visible.filter(account => account.role === role).map(account =>
        <label className="request-permission" key={account.id}>
          <input type="checkbox" checked={group.members.includes(account.id)}
            onChange={event => change(account, event.target.checked)} />
          {account.email}
        </label>)}
    </fieldset>)}
  </div>
}

function Resources({ group, token, teacher }) {
  const [editing, setEditing] = useState(false)
  const { data, busy, error, run, feedback } = usePortal(token, api => api('groups/' + group.id + '/resources'))
  return <>
    <div className="row">
      <h3>Ressources</h3>
      {teacher && <button disabled={busy || !!error} onClick={() => setEditing(true)}>
        <Plus size={18} aria-hidden />Publier une ressource
      </button>}
    </div>
    {feedback}
    {!data?.length && !busy && !error && <p className="empty">Aucune ressource publiée dans ce groupe.</p>}
    {!error && data?.map(item => <article key={item.id} className="resource">
      <div className="row">
        <FileText size={20} aria-hidden />
        <time dateTime={item.published_at}>{dateTime(item.published_at)}</time>
      </div>
      <h4>{item.title}</h4>
      <p className="copy">{item.body}</p>
      {item.url && <a href={item.url} target="_blank" rel="noopener noreferrer"
        aria-label={'Ouvrir le lien (nouvel onglet) · ' + item.title}>
        <ExternalLink size={16} aria-hidden />Ouvrir le lien (nouvel onglet)
      </a>}
    </article>)}
    {editing && <Editor token={token} group={group} close={() => setEditing(false)} saved={() => {
      run(() => 'Ressource publiée.')
    }} />}
  </>
}

export default function Courses({ token, user }) {
  const admin = user.role === 'Administrateur'
  const [selected, select] = useState(null)
  const [creating, create] = useState(false)
  const [revision, setRevision] = useState(0)
  const { data, busy, error, run, feedback } = usePortal(token, async api => {
    if (!admin) return { groups: await api('groups') }
    const [groups, accounts] = await Promise.all([api('admin/groups'), api('admin/accounts')])
    return { groups, accounts }
  })
  const groups = error ? [] : data?.groups ?? []
  const current = groups.find(g => g.id === selected) ?? groups[0]

  return <div className="courses">
    <div className="row">
      <h1>{admin ? 'Cours et groupes' : 'Mes cours'}</h1>
      <button className="secondary" disabled={busy} onClick={() => {
        run().then(() => setRevision(n => n + 1))
      }}><RefreshCw size={16} aria-hidden />Actualiser</button>
      {admin && <button onClick={() => create(true)}><Plus size={18} aria-hidden />Créer un groupe</button>}
    </div>
    <p className="muted">{admin ? 'Créez un groupe par cours et attribuez les accès à ses membres.'
      : 'Retrouvez les ressources pédagogiques de vos groupes.'}</p>
    {feedback}
    {!busy && !error && !current && <p className="empty">{admin
      ? 'Créez un premier groupe pour commencer.' : 'Aucun groupe ne vous a encore été attribué.'}</p>}
    {current && <div className="course-layout">
      <section className="panel group-list">
        <h2><Users size={19} aria-hidden />Groupes ({groups.length})</h2>
        {groups.map(group => <button key={group.id} aria-pressed={current.id === group.id}
          onClick={() => select(group.id)} disabled={busy}>
          <strong>{group.course}</strong>
          <span>{group.name}</span>
        </button>)}
      </section>
      <section aria-labelledby="course-heading">
        <div className="course-heading" aria-live="polite">
          <span><BookOpen size={19} aria-hidden />{current.name}</span>
          <h2 id="course-heading">{current.course}</h2>
          {admin && <span>{current.members.length} membre{current.members.length > 1 && 's'}</span>}
        </div>
        {admin
          ? <Members key={current.id} group={current} accounts={data.accounts} busy={busy} run={run} />
          : <Resources key={current.id + '-' + revision} group={current} token={token}
              teacher={user.role === 'Enseignant'} />}
      </section>
    </div>}
    {creating && <Editor token={token} close={() => create(false)} saved={id => {
      select(id)
      run()
    }} />}
  </div>
}
