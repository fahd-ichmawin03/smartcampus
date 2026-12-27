import React, { useRef, useState } from 'react'
import { Pencil, Plus, Tag } from 'lucide-react'
import { dateTime, usePortal } from '../usePortal'

export const path = '/annonces'
export const label = 'Annonces'
export const order = 1

const roles = ['Étudiant', 'Agent administratif', 'Administrateur']

function searchKey(text) {
  return text.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
}

function Categories({ categories, busy, run }) {
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState(null)
  const [draft, setDraft] = useState('')
  const [name, setName] = useState('')
  const input = useRef(null)
  const label = (editing ? name : draft).trim()
  const duplicate = label && categories.some(c => c.id !== editing?.id &&
    c.label.toLowerCase() === label.toLowerCase())
  const visible = categories.filter(c => searchKey(c.label).includes(searchKey(query)))

  function edit(category) {
    setEditing(category)
    setName(category?.label ?? '')
    input.current.focus()
  }

  function save(event) {
    event.preventDefault()
    if (!label || duplicate || busy || label === editing?.label) return
    run(async api => {
      const path = 'announcements/categories' + (editing ? '/' + editing.id : '')
      await api(path, editing ? 'PUT' : 'POST', { label })
      if (editing) setEditing(null)
      else setDraft('')
      setQuery('')
      return editing ? 'Catégorie renommée.' : 'Catégorie créée.'
    })
  }

  return <details className="panel categories" open={!categories.length}>
    <summary>Gérer les catégories <span className="badge">{categories.length}</span></summary>
    <form onSubmit={save}>
      <label htmlFor="category-name">{editing ? 'Renommer « ' + editing.label + ' »' : 'Nouvelle catégorie'}</label>
      <div className="category-line">
        <input id="category-name" ref={input} name="label" required maxLength="80" disabled={busy}
          placeholder="Ex. Vie étudiante" value={editing ? name : draft}
          aria-invalid={Boolean(duplicate)} aria-describedby={duplicate ? 'category-error' : undefined}
          onChange={event => (editing ? setName : setDraft)(event.target.value)} />
        <button disabled={busy || !label || duplicate || label === editing?.label}>
          {editing ? 'Enregistrer' : <><Plus size={18} aria-hidden />Ajouter la catégorie</>}
        </button>
        {editing && <button type="button" className="secondary" disabled={busy} onClick={() => edit(null)}>Annuler</button>}
      </div>
      {duplicate && <p id="category-error" role="alert">Cette catégorie existe déjà.</p>}
    </form>
    {categories.length === 0 ? <p className="muted">Créez une première catégorie pour rédiger une annonce.</p> :
      <>
        <label>Rechercher une catégorie
          <input type="search" value={query} onChange={event => setQuery(event.target.value)} />
        </label>
        {!visible.length && <p className="muted" role="status">Aucune catégorie trouvée.</p>}
        <ul>
          {visible.map(c => <li className="category-line" key={c.id}>
            <Tag size={18} aria-hidden />
            <strong>{c.label}</strong>
            {c.mine ? <button className="secondary" disabled={busy || Boolean(editing)}
              aria-label={'Renommer ' + c.label} onClick={() => edit(c)}>
              <Pencil size={16} aria-hidden />Renommer
            </button> : <span className="muted">Lecture seule</span>}
          </li>)}
        </ul>
      </>}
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
  const options = new Map(items.map(item => [String(item.category_id), item.category]))
  const selected = options.has(category) ? category : ''
  const visible = items.filter(item => !selected || selected === String(item.category_id))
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
      <select value={selected} onChange={e => filter(e.target.value)}>
        <option value="">Toutes les catégories</option>
        {[...options].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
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
