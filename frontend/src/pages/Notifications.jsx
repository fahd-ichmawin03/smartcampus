import React from 'react'
import { dateTime, usePortal } from '../usePortal'

export const path = '/notifications'
export const label = 'Notifications'
export const order = 3

export default function Notifications({ token }) {
  const { data, busy, run, feedback } = usePortal(token, api => api('notifications'))
  return <>
    <div className="row">
      <h1>Notifications</h1>
      <button className="secondary" disabled={busy} onClick={() => run()}>Actualiser</button>
    </div>
    {feedback}
    {data?.length === 0 && <p className="empty">Aucune notification.</p>}
    {data?.length > 0 && <p>Non lues · {data.filter(n => !n.read_at).length}</p>}
    {data?.map(item => <article className={item.read_at ? '' : 'unread'} key={item.id}>
      <div className="row">
        <div><strong>{item.message}</strong><br /><time>{dateTime(item.created_at)}</time></div>
        {item.read_at ? <span className="muted">Lue</span> :
          <button disabled={busy} onClick={() => run(async api => {
            await api('notifications/' + item.id + '/read', 'PUT')
            return 'Notification marquée comme lue.'
          })}>Marquer comme lue</button>}
      </div>
    </article>)}
  </>
}
