import React, { useState } from 'react'
import { Download, FileImage, FileText, Paperclip, RefreshCw, Upload } from 'lucide-react'
import { dateTime, usePortal } from './usePortal'
import './attachments.css'

function size(bytes) {
  if (bytes < 1024) return bytes + ' octets'
  if (bytes < 1024 ** 2) return Math.ceil(bytes / 1024) + ' Ko'
  return (bytes / 1024 ** 2).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' Mo'
}

function UploadForm({ data, busy, submit }) {
  const [file, choose] = useState(null)
  if (!data.open) return <p className="muted">Cette demande est clôturée. Le dépôt est fermé.</p>
  if (!data.retention_days) return <p className="muted">Dépôt désactivé en attente de la validation de la durée de conservation.</p>
  if (data.files.length >= data.max_files) return <p className="muted">Nombre maximal de justificatifs atteint.</p>

  const tooLarge = file && file.size > data.max_bytes
  return <form onSubmit={event => {
    event.preventDefault()
    const form = event.currentTarget
    submit(file, () => {
      form.reset()
      choose(null)
    })
  }}>
    <div className="file-picker">
      <label>
        <Upload aria-hidden size={19} />
        <span>{file ? file.name : 'Choisir un fichier'}</span>
        <input type="file" required aria-label="Choisir un fichier" aria-describedby="file-help"
          accept=".pdf,.jpg,.jpeg,.png" disabled={busy}
          onChange={event => choose(event.target.files[0] ?? null)} />
      </label>
      <button disabled={busy || !file || tooLarge}>Ajouter le justificatif</button>
    </div>
    <p className="muted" id="file-help">PDF, JPEG ou PNG · {size(data.max_bytes)} maximum par fichier ·
      Conservation de {data.retention_days} jour{data.retention_days > 1 && 's'} après dépôt.</p>
    {tooLarge && <p role="alert">Ce fichier dépasse {size(data.max_bytes)}. Choisissez un fichier plus léger.</p>}
  </form>
}

export default function Attachments({ token, requestId, agent }) {
  const path = 'requests/' + requestId + '/attachments'
  const { data, busy, run, feedback } = usePortal(token, api => api(path))

  function upload(file, reset) {
    run(async api => {
      await api(path, 'POST', file)
      reset()
      return 'Justificatif ajouté.'
    })
  }

  function download(file) {
    run(async api => {
      const blob = await api(path + '/' + file.id)
      const link = document.createElement('a')
      link.href = URL.createObjectURL(blob)
      link.download = file.filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
      return 'Téléchargement lancé.'
    })
  }

  return <section className="attachments" aria-labelledby="attachment-title">
    <div className="row">
      <h3 id="attachment-title"><Paperclip size={19} aria-hidden />Justificatifs
        {data && <span className="badge">{data.files.length} / {data.max_files}</span>}
      </h3>
      <button className="secondary" aria-label="Actualiser les justificatifs" disabled={busy}
        onClick={() => run()}><RefreshCw size={16} aria-hidden /></button>
    </div>
    {feedback}
    {data && !agent && <UploadForm data={data} busy={busy} submit={upload} />}
    {data?.files.length === 0 && <p className="muted">Aucun justificatif joint.</p>}
    {!!data?.files.length && <ul>
      {data.files.map(file => {
        const Icon = file.media_type === 'application/pdf' ? FileText : FileImage
        return <li key={file.id}>
          <Icon size={23} aria-hidden />
          <div>
            <strong>{file.filename}</strong>
            <div className="muted">{size(file.size)} · Disponible jusqu’au <time dateTime={file.expires_at}>{dateTime(file.expires_at)}</time></div>
          </div>
          <button className="secondary" disabled={busy} onClick={() => download(file)}
            aria-label={'Télécharger ' + file.filename}><Download size={17} aria-hidden />Télécharger</button>
        </li>
      })}
    </ul>}
  </section>
}
