import React, { useState } from 'react'
import { dateTime, usePortal } from './usePortal'
import './integration.css'

function Totals({ report }) {
  return report.rejected
    ? <span role="alert">{report.error}</span>
    : <span>{report.created} créations · {report.updated} mises à jour · {report.unchanged} inchangés</span>
}

export default function Integration({ token }) {
  const [preview, setPreview] = useState(null)
  const [confirmed, setConfirmed] = useState(false)
  const { busy, data, run, feedback } = usePortal(token, api => api('admin/si'))
  if (!data && busy) return <p role="status">Vérification des connecteurs…</p>
  if (data && !data.enabled) return null
  function simulate() {
    setConfirmed(false)
    setPreview(null)
    run(async api => {
      setPreview(await api('admin/si/preview', 'POST'))
      return 'Aperçu calculé. Aucune donnée métier modifiée.'
    })
  }
  function apply() {
    if (!confirmed || !preview) return
    const id = preview.id
    setPreview(null)
    setConfirmed(false)
    run(async api => {
      const result = await api('admin/si/apply', 'POST', { preview: id, confirm: true })
      return result.report.rejected ? result.report.error : 'Synchronisation terminée.'
    })
  }
  const last = data?.history.find(entry => entry.mode === 'apply')
  return <section className="panel si-panel" aria-labelledby="si-title" aria-busy={busy}>
    <h2 id="si-title">Intégration SI · Démonstration locale</h2>
    {feedback}
    {!data ? <button onClick={() => run()}>Réessayer</button> : <>
      <p>Source fictive · Annuaire, scolarité et agenda · Aucun transfert externe</p>
      <p>{last ? 'Dernière application le ' + dateTime(last.stamp) : 'Aucune application récente.'}</p>
      <button disabled={busy} onClick={simulate}>Prévisualiser la synchronisation</button>
      {preview && <div className="si-preview">
        <Totals report={preview.report} />
        {!preview.report.rejected && <>
          <label><input type="checkbox" checked={confirmed} disabled={busy}
            onChange={event => setConfirmed(event.target.checked)} /> Je confirme cet aperçu valable cinq minutes</label>
          <button disabled={busy || !confirmed} onClick={apply}>Appliquer la synchronisation</button>
        </>}
      </div>}
      <details><summary>Historique récent ({data.history.length})</summary>
        {!data.history.length && <p>Aucune opération.</p>}
        <ol>{data.history.map((entry, index) => <li key={index}>
          {dateTime(entry.stamp)} · {entry.mode === 'apply' ? 'Application' : 'Aperçu'} · <Totals report={entry.report} />
        </li>)}</ol>
      </details>
    </>}
  </section>
}
