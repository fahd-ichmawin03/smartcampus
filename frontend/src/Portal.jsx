import React, { useEffect, useRef, useState } from 'react'
import { Bell, BookOpen, CalendarDays, ClipboardList, Files, GraduationCap,
  House, LogOut, Megaphone, Menu, ShieldCheck, UserRound, Users, X } from 'lucide-react'
import Accounts from './Accounts'
import Dashboard from './Dashboard'
import { usePortal } from './usePortal'
import { useNotifications } from './useNotifications'
import './portal.css'

const pages = [
  { path: '/', label: 'Accueil', default: Dashboard },
  ...Object.values(import.meta.glob('./pages/*.jsx', { eager: true })).sort((a, b) => a.order - b.order),
  { path: '/admin/comptes', label: 'Gestion des comptes', role: 'Administrateur', default: Accounts },
  { path: '/profil', label: 'Mon profil', default: Profile },
]

const icons = {
  '/': House, '/annonces': Megaphone, '/demandes': Files, '/traitement': ClipboardList,
  '/cours': BookOpen, '/agenda': CalendarDays, '/notifications': Bell, '/admin/comptes': Users, '/profil': UserRound,
}

export function Brand() {
  return <a href="/" className="brand"><GraduationCap size={34} aria-hidden />SmartCampus</a>
}

function Profile({ token, links, logout, busy }) {
  const { data: user, feedback } = usePortal(token, api => api('me'))
  if (!user) return feedback
  const initial = Array.from(user.email)[0].toLocaleUpperCase('fr')
  return <>
    <div className="row">
      <h1>Mon profil</h1>
      <a href="/">Retour à mon espace</a>
    </div>
    <div className="profile-card">
      <span className="avatar" aria-hidden>{initial}</span>
      <dl>
        <dt>E-mail</dt>
        <dd>{user.email}</dd>
        <dt>Rôle</dt>
        <dd><span className="badge">{user.role}</span></dd>
      </dl>
    </div>
    <div className="profile-sections">
      <section className="panel">
        <h2>Mes services</h2>
        {links.filter(page => !['/', '/profil'].includes(page.path)).map(({ path, label }) => {
          const Icon = icons[path] || Files
          return <a key={path} href={path}><Icon size={20} aria-hidden />{label}</a>
        })}
      </section>
      <section className="panel">
        <h2><ShieldCheck size={22} aria-hidden />Ma session</h2>
        <p className="muted">Sur un appareil partagé, déconnectez-vous avant de quitter le portail.</p>
        <button className="secondary" disabled={busy} onClick={logout}>
          <LogOut size={18} aria-hidden />Se déconnecter
        </button>
      </section>
    </div>
  </>
}

export function Portal({ user, token, logout, busy, message }) {
  const drawer = useRef(null)
  const content = useRef(null)
  const [route, setRoute] = useState(window.location.pathname + window.location.search)
  const [path, query] = route.split('?')
  const rawId = new URLSearchParams(query).get('id')
  const target = /^[1-9]\d{0,17}$/.test(rawId) ? rawId : null
  const links = pages.filter(page => page.roles ? page.roles.includes(user.role) : !page.role || page.role === user.role)
  const active = links.find(page => page.path === path) || links[0]
  const Page = active.default
  const notices = useNotifications(token, active.path)

  function showPage() {
    drawer.current?.close()
    setRoute(window.location.pathname + window.location.search)
    content.current?.focus({ preventScroll: true })
  }

  function navigate(event) {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return

    // Only handle plain links to services available to this user.
    const link = event.target.closest('a[href]')
    if (!link || link.target || link.hasAttribute('download')) return
    const href = link.getAttribute('href')
    if (!href || !links.some(page => page.path === href.split('?')[0])) return

    event.preventDefault()
    openPage(href)
  }

  function openPage(href) {
    if (href !== route) window.history.pushState(null, '', href)
    showPage()
    window.scrollTo(0, 0)
  }

  useEffect(() => {
    window.addEventListener('popstate', showPage)
    return () => window.removeEventListener('popstate', showPage)
  }, [])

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
          {page.path === '/notifications' && notices.unread > 0 && <span className="nav-count">
            {notices.unread}<span className="notice-sr"> non lue{notices.unread === 1 ? '' : 's'}</span>
          </span>}
        </a>
      })}
    </nav>
    <div className="identity">
      <strong>{user.role}</strong>
      <div>{user.email}</div>
      <button disabled={busy} onClick={logout}><LogOut size={18} aria-hidden />Se déconnecter</button>
    </div>
  </>
  return <div className="shell" onClick={navigate}>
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
    <main ref={content} className="portal" id="contenu" tabIndex="-1">
      {message && <p role="alert">{message}</p>}
      {Page === Profile
        ? <Profile token={token} links={links} logout={logout} busy={busy} />
        : <Page key={route} token={token} user={user} target={target} notices={notices} openPage={openPage} />}
    </main>
  </div>
}
