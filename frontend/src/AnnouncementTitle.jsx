import React, { useEffect, useId, useRef, useState } from 'react'
import { X } from 'lucide-react'
import { CampusTime, CopyButton } from './Search'

export default function AnnouncementTitle({ item, heading: Heading = 'h2' }) {
  const dialog = useRef(null)
  const titleId = useId()
  const [opened, setOpened] = useState(false)

  useEffect(() => {
    if (opened) dialog.current.showModal()
  }, [opened])

  return <>
    <Heading><button type="button" className="card-title" aria-haspopup="dialog"
      onClick={() => setOpened(true)}>{item.title}</button></Heading>
    {opened && <dialog className="announcement-reader" aria-labelledby={titleId} ref={dialog}
      onClose={() => setOpened(false)}>
      <div className="row">
        <span className="badge">{item.category}</span>
        {item.status && item.status !== 'Publiée' && <strong>{item.status}</strong>}
        <button type="button" className="secondary" onClick={() => dialog.current.close()}>
          <X size={18} aria-hidden />Fermer
        </button>
      </div>
      <h2 id={titleId}>{item.title}</h2>
      <CampusTime value={item.published_at ?? item.created_at} />
      <p className="copy">{item.body}</p>
      <CopyButton text={item.title + '\n' + item.body} label="Copier l’annonce" />
    </dialog>}
  </>
}
