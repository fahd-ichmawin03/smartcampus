import React, { useEffect, useRef } from 'react'
import { Bell, ClipboardList, Files, GraduationCap,
  House, LogOut, Megaphone, Menu, UserRound, Users, X } from 'lucide-react'
import Accounts from './Accounts'
import Dashboard from './Dashboard'
import './portal.css'

const pages = [
  { path: '/', label: 'Accueil', default: Dashboard },
  ...Object.values(import.meta.glob('./pages/*.jsx', { eager: true })).sort((a, b) => a.order - b.order),
  { path: '/admin/comptes', label: 'Gestion des comptes', role: 'Administrateur', default: Accounts },
  { path: '/profil', label: 'Mon profil', default: Profile },
]

const icons = {
  '/': House, '/annonces': Megaphone, '/demandes': Files, '/traitement': ClipboardList,
  '/notifications': Bell, '/admin/comptes': Users, '/profil': UserRound,
}

export function Brand() {
  return <a href="/" className="brand"><GraduationCap size={34} aria-hidden />SmartCampus</a>
}

function Profile({ user }) {
  return <>
    <h1>Mon profil</h1>
    <dl className="panel"><dt>E-mail</dt><dd>{user.email}</dd><dt>Rôle</dt><dd>{user.role}</dd></dl>
    <a href="/">Retour à mon espace</a>
  </>
}

export function Portal({ user, token, logout, busy, message }) {
  const drawer = useRef(null)
  const links = pages.filter(page => !page.role || page.role === user.role)
  const active = links.find(page => page.path === window.location.pathname) || links[0]
  const Page = active.default

  useEffect(() => {
    document.title = active.label + ' · SmartCampus'
    return () => { document.title = 'SmartCampus · Espace campus' }
  }, [active.label])

  useEffect(() => {
    const desktop = matchMedia('(min-width: 56rem)')
    const close = () => drawer.current?.close()
    desktop.addEventListener('change', close)
    return () => desktop.removeEventListener('change', close)
  }, [])

  const menu = <>
    <Brand />
    <nav aria-label="Services du campus">
      {links.map(page => {
        const Icon = icons[page.path] || Files
        return <a key={page.path} href={page.path} aria-current={page === active ? 'page' : undefined}>
          <Icon size={20} aria-hidden />{page.label}
        </a>
      })}
    </nav>
    <div className="identity">
      <strong>{user.role}</strong>
      <div>{user.email}</div>
      <button disabled={busy} onClick={logout}><LogOut size={18} aria-hidden />Se déconnecter</button>
    </div>
  </>
  return <div className="shell">
    <a className="skip" href="#contenu">Aller au contenu</a>
    <aside className="sidebar">{menu}</aside>
    <header className="mobile">
      <Brand />
      <button aria-label="Ouvrir le menu" aria-haspopup="dialog" onClick={() => drawer.current.showModal()}>
        <Menu aria-hidden />
      </button>
    </header>
    <dialog ref={drawer} aria-label="Navigation" className="sidebar">
      <button aria-label="Fermer le menu" onClick={() => drawer.current.close()}><X aria-hidden /></button>
      {menu}
    </dialog>
    <main className="portal" id="contenu" tabIndex="-1">
      {message && <p role="alert">{message}</p>}
      <Page token={token} user={user} />
    </main>
  </div>
}
