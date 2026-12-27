import React from 'react'
import { Download, FolderOpen } from 'lucide-react'
import { usePortal } from '../usePortal'
import '../catalog.css'

export const path = '/admin/catalogue'
export const label = 'Catalogue des services'
export const role = 'Administrateur'
export const order = 90

function ServiceForm({ item, categories, busy, run }) {
  function save(event) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = Object.fromEntries(new FormData(form))
    const body = {
      label: fields.label, category_id: Number(fields.category_id), target_days: Number(fields.target_days),
      is_active: fields.active === 'on',
    }
    run(async api => {
      if (item) {
        await api('admin/catalog/types/' + encodeURIComponent(item.code), 'PUT', { ...body, version: item.version })
      } else {
        await api('admin/catalog/types', 'POST', { ...body, code: fields.code })
        form.reset()
      }
      return 'Service enregistré.'
    })
  }
  return <form className="catalog-form" onSubmit={save}>
    {!item && <label>Code stable<input name="code" required maxLength={80} pattern="[a-z0-9]+(-[a-z0-9]+)*"
      aria-describedby="catalog-code-help" /><small id="catalog-code-help">Lettres minuscules, chiffres et tirets.</small></label>}
    <label>Nom du service<input name="label" required maxLength={100} defaultValue={item?.label} /></label>
    <label>Catégorie<select name="category_id" defaultValue={item?.category_id ?? 1}>
      {categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
    <label>Délai cible en jours calendaires<input type="number" name="target_days" required min={1} max={365}
      defaultValue={item?.target_days ?? ''} /></label>
    <label className="catalog-toggle"><input type="checkbox" name="active" defaultChecked={item?.is_active ?? true} />
      Ouvert aux nouveaux dépôts</label>
    <button disabled={busy}>Enregistrer le service</button>
  </form>
}

export default function Catalog({ token }) {
  const { data, busy, run, feedback } = usePortal(token, api => api('admin/catalog'))
  function addCategory(event) {
    event.preventDefault()
    const form = event.currentTarget
    const name = new FormData(form).get('name')
    run(async api => {
      await api('admin/catalog/categories', 'POST', { name })
      form.reset()
      return 'Catégorie créée.'
    })
  }
  function download() {
    run(async api => {
      const blob = await api('admin/catalog/volumes.csv')
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = 'volumes-services.csv'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      return 'Export CSV téléchargé.'
    })
  }
  return <div className="catalog-page">
    <h1>Catalogue des services</h1>
    {feedback}
    {data && <>
      <div className="catalog-tools">
        <a href="/admin/comptes">Gérer les habilitations des agents</a>
        <button className="secondary" disabled={busy} onClick={() => run()}>Actualiser le catalogue</button>
      </div>
      <section className="panel">
        <h2>Types de demandes</h2>
        {data.categories.map(category => <section key={category.id} className="catalog-group">
          <h3><FolderOpen aria-hidden="true" size={18} /> {category.name}</h3>
          {data.types.filter(item => item.category_id === category.id).map(item =>
            <details key={item.code + ':' + item.version} className="catalog-item">
              <summary><strong>{item.label}</strong> · {item.is_active ? 'Actif' : 'Inactif'}
                {' · '}{item.target_days == null ? 'Délai à définir' : item.target_days + ' j'}</summary>
              <ServiceForm item={item} categories={data.categories} busy={busy} run={run} />
            </details>)}
        </section>)}
        <details className="catalog-item"><summary>Ajouter un type de demande</summary>
          <ServiceForm categories={data.categories} busy={busy} run={run} /></details>
        <details className="catalog-item"><summary>Ajouter une catégorie</summary>
          <form className="catalog-form" onSubmit={addCategory}>
            <label>Nom de la catégorie<input required name="name" maxLength={100} /></label>
            <button disabled={busy}>Créer la catégorie</button>
          </form></details>
      </section>
      <section className="panel">
        <div className="catalog-tools"><h2>Suivi des demandes</h2>
          <button disabled={busy} onClick={download}><Download aria-hidden="true" size={16} /> Exporter en CSV</button></div>
        <table><caption>Nombre de demandes par type et par statut</caption>
          <thead><tr><th scope="col">Type</th><th scope="col">Statut</th><th scope="col">Demandes</th></tr></thead>
          <tbody>{data.volumes.map(row => <tr key={row.code + ':' + row.status}>
            <th scope="row">{row.label}</th><td>{row.status || 'Aucune demande'}</td><td>{row.total}</td>
          </tr>)}</tbody>
        </table>
      </section>
    </>}
  </div>
}
