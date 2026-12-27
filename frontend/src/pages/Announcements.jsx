import React, { useState } from 'react'
import { dateTime, usePortal } from '../usePortal'

export const path = '/annonces'
export const label = 'Annonces'
export const order = 1

const roles = ['Étudiant', 'Agent administratif', 'Administrateur']

function Categories({ categories, busy, run }) {
  function save(event, id) {
    event.preventDefault()
    const form = event.currentTarget
    const body = Object.fromEntries(new FormData(form))
    run(async api => {
      await api('announcements/categories' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', body)
      if (!id) form.reset()
      return id ? 'Catégorie renommée.' : 'Catégorie créée.'
    })
  }
  return <details className="panel" open={!categories.length}>
    <summary>Gérer les catégories</summary>
    <form onSubmit={e => save(e)}>
      <label>Nouvelle catégorie<input required name="label" maxLength="80" /></label>
      <button disabled={busy}>Ajouter la catégorie</button>
    </form>
    {categories.filter(c => c.mine).map(c => <form key={c.id} onSubmit={e => save(e, c.id)}>
      <label>Nom de la catégorie<input name="label" required defaultValue={c.label} maxLength="80" /></label>
      <button disabled={busy} className="secondary">Renommer</button>
    </form>)}
  </details>
}

function Editor({ item, close, categories, busy, run }) {
  const [missingAudience, setMissingAudience] = useState(false)
  const published = item.status === 'Publiée'
  function save(event) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const body = {
      title: fields.get('title'), body: fields.get('body'), category_id: Number(fields.get('category_id')),
      audience: published ? item.audience : fields.getAll('audience'),
    }
    if (!body.audience.length) {
      setMissingAudience(true)
      event.currentTarget.querySelector('[name=audience]').focus()
      return
    }
    run(async api => {
      if (item.id) await api('announcements/' + item.id, 'PUT', { ...body, version: item.version })
      else await api('announcements', 'POST', body)
      close()
      return item.id ? 'Annonce modifiée.' : 'Brouillon enregistré.'
    })
  }
  return <form className="panel" onSubmit={save}>
    <h2>{item.id ? 'Modifier l’annonce' : 'Nouvelle annonce'}</h2>
    <label>Titre<input required maxLength="160" name="title" defaultValue={item.title} /></label>
    <label>Catégorie<select name="category_id" defaultValue={item.category_id} required>
      {categories.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
    </select></label>
    <label>Contenu<textarea name="body" rows="5" required maxLength="5000" defaultValue={item.body} /></label>
    <fieldset aria-describedby={missingAudience ? 'audience-error' : undefined} disabled={published} onChange={() => setMissingAudience(false)}>
      <legend>{published ? 'Audience fixée à la publication' : 'Audience · au moins un rôle'}</legend>
      {roles.map(role => <label className="request-permission" key={role}>
        <input type="checkbox" name="audience" value={role} defaultChecked={item.audience?.includes(role)} />
        {role}
      </label>)}
    </fieldset>
    {missingAudience && <p id="audience-error" role="alert" className="error">Sélectionnez au moins un rôle.</p>}
    <div className="actions">
      <button disabled={busy}>{item.id ? 'Enregistrer' : 'Enregistrer le brouillon'}</button>
      <button type="button" className="secondary" onClick={close}>Annuler</button>
    </div>
  </form>
}

export default function Announcements({ token, user }) {
  const staff = user.role === 'Agent administratif'
  const [mine, setMine] = useState(false)
  const [editing, edit] = useState(null)
  const [category, filter] = useState('')
  const { data, busy, run, feedback } = usePortal(token, async api => {
    const [feed, owned, categories] = await Promise.all([
      api('announcements'), staff ? api('announcements?mine=true') : [],
      staff ? api('announcements/categories') : [],
    ])
    return { feed, owned, categories }
  })
  const items = data ? (mine ? data.owned : data.feed) : []
  const visible = items.filter(item => !category || category === item.category)
  function change(item, action) {
    run(async api => {
      await api('announcements/' + item.id + '/' + action, 'POST', { version: item.version })
      return action === 'publish' ? 'Annonce publiée.' : 'Annonce archivée.'
    })
  }
  return <>
    <div className="row">
      <h1>{mine ? 'Mes annonces' : 'Annonces du campus'}</h1>
      {staff && <button onClick={() => { setMine(!mine); edit(null); filter('') }}>
        {mine ? 'Voir les publications' : 'Mes annonces'}
      </button>}
      <button className="secondary" disabled={busy} onClick={() => { edit(null); filter(''); run() }}>Actualiser</button>
    </div>
    {feedback}
    {mine && data && <>
      <Categories categories={data.categories} busy={busy} run={run} />
      {editing ? <Editor item={editing} categories={data.categories} busy={busy} run={run} close={() => edit(null)} />
        : <button disabled={busy || !data.categories.length} onClick={() => edit({})}>Nouvelle annonce</button>}
    </>}
    {items.length > 0 && <div className="actions"><label>Filtrer par catégorie
      <select value={category} onChange={e => filter(e.target.value)}>
        <option value="">Toutes les catégories</option>
        {[...new Set(items.map(item => item.category))].map(name => <option key={name}>{name}</option>)}
      </select>
    </label></div>}
    {data && !visible.length && <p className="empty">{mine ? 'Aucune annonce dans cette sélection.' : 'Aucune annonce publiée dans cette sélection.'}</p>}
    {visible.map(item => <article key={item.id}>
      <div className="row">
        <span className="badge">{item.category}</span>
        {mine && <strong>{item.status}</strong>}
        {item.published_at && <time>{dateTime(item.published_at)}</time>}
      </div>
      <h2>{item.title}</h2>
      <p className="copy">{item.body}</p>
      {mine && <p className="muted">{item.audience.join(' · ')}</p>}
      {mine && !editing && item.status !== 'Archivée' && <div className="actions">
        {item.status === 'Brouillon' && <button disabled={busy} onClick={() => change(item, 'publish')}>Publier</button>}
        <button className="secondary" disabled={busy} onClick={() => edit(item)}>Modifier</button>
        <button className="secondary" disabled={busy} onClick={() => change(item, 'archive')}>Archiver</button>
      </div>}
    </article>)}
  </>
}
