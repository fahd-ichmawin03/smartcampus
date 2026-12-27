import React, { useState } from 'react'
import { Download, FileImage, FileText, Paperclip, RefreshCw, Upload, X } from 'lucide-react'
import { dateTime, usePortal } from './usePortal'
import './attachments.css'

function size(bytes) {
  if (bytes < 1024) return bytes + ' octets'
  if (bytes < 1024 ** 2) return Math.ceil(bytes / 1024) + ' Ko'
  return (bytes / 1024 ** 2).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) + ' Mo'
}

function FileHelp({ data, id }) {
  return <p className="muted" id={id}>PDF, JPEG ou PNG · {size(data.max_bytes)} maximum par fichier ·
    Conservation de {data.retention_days} jour{data.retention_days > 1 && 's'} après dépôt.</p>
}

export function PendingFiles({ policy, files, change, busy, error, setError }) {
  if (!policy.retention_days) {
    return <p className="muted">Le dépôt de justificatifs est désactivé. Vous pouvez envoyer votre demande sans pièce jointe.</p>
  }

  function add(event) {
    const selection = Array.from(event.target.files)
    event.target.value = ''
    if (selection.length + files.length > policy.max_files) {
      setError('Sélection non ajoutée. Vous pouvez joindre jusqu’à ' + policy.max_files + ' fichiers.')
      return
    }
    const invalid = selection.find(file => !file.size || file.size > policy.max_bytes ||
      !/\.(pdf|png|jpe?g)$/i.test(file.name))
    if (invalid) {
      setError('Sélection non ajoutée. Vérifiez le format et la taille de « ' + invalid.name + ' ».')
      return
    }
    setError('')
    change([...files, ...selection])
  }

  return <section className="attachments pending-files" aria-labelledby="pending-title">
    <div className="row">
      <h3 id="pending-title"><Paperclip size={19} aria-hidden />Justificatifs
        <span className="muted">Facultatif</span>
      </h3>
      <span className="badge" aria-live="polite">{files.length} / {policy.max_files}</span>
    </div>
    <FileHelp data={policy} id="pending-help" />
    {files.length < policy.max_files && <div className="file-picker">
      <label>
        <Upload size={19} aria-hidden />
        <span>{files.length ? 'Ajouter d’autres fichiers' : 'Choisir des fichiers'}</span>
        <input type="file" multiple accept=".pdf,.jpg,.jpeg,.png" aria-describedby="pending-help"
          disabled={busy} onChange={add} />
      </label>
    </div>}
    {error && <div className="row" role="alert">
      <span>{error}</span>
      <button type="button" className="secondary" onClick={() => setError('')}>Ignorer cette sélection</button>
    </div>}
    {!!files.length && <ul>
      {files.map((file, index) => {
        const Icon = file.type === 'application/pdf' ? FileText : FileImage
        return <li key={index}>
          <Icon aria-hidden size={22} />
          <div><strong>{file.name}</strong><div className="muted">{size(file.size)}</div></div>
          <button type="button" disabled={busy} className="secondary" aria-label={'Retirer ' + file.name}
            onClick={() => {
              change(files.filter((_, i) => i !== index))
              setError('')
            }}><X size={16} aria-hidden />Retirer</button>
        </li>
      })}
    </ul>}
  </section>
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
    <FileHelp data={data} id="file-help" />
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
