import React from 'react'
import './portal.css'

const pages = Object.values(import.meta.glob('./pages/*.jsx', { eager: true }))
  .sort((a, b) => a.order - b.order)

export function Portal({ user, token, logout, busy }) {
  const links = pages.filter(page => !page.role || page.role === user.role)
  const path = window.location.pathname
  const active = links.find(page => page.path === path) || links[0]
  const Page = active?.default

  return <main className="portal">
    <div className="identity">
      <div><strong>{user.role}</strong><br />{user.email}</div>
      <a href="/profil">Mon profil</a>
      {user.role === 'Administrateur' && <a href="/admin/comptes">Gestion des comptes</a>}
      <button className="secondary" disabled={busy} onClick={logout}>Se déconnecter</button>
    </div>
    <nav aria-label="Services du campus">
      {links.map(page => <a key={page.path} href={page.path}
        aria-current={page === active ? 'page' : undefined}>{page.label}</a>)}
    </nav>
    {Page && <Page token={token} user={user} />}
  </main>
}
