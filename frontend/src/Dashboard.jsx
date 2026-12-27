import React, { useEffect } from 'react'
import { Bell, BookOpen, ClipboardList, Files, Megaphone, RefreshCw, Users } from 'lucide-react'
import { dateTime, usePortal } from './usePortal'
import AnnouncementTitle from './AnnouncementTitle'
import './dashboard.css'

const statuses = ['Soumise', 'En cours', 'En attente de précision', 'Complétée', 'Rejetée']

function Shortcut({ href, icon: Icon, label, value }) {
  return <a className="metric" href={href}>
    <Icon size={24} aria-hidden />
    <span>{label}<strong>{value}</strong></span>
  </a>
}

function Distribution({ counts, total, title }) {
  return <section className="panel distribution">
    <div className="row"><h2>{title}</h2><span className="badge">Total · {total}</span></div>
    {total === 0 ? <p className="muted">Aucune demande à afficher.</p> :
      <dl>
        {statuses.map(status => {
          const count = counts[status] ?? 0
          return <div key={status}>
            <dt>{status}</dt>
            <dd>{count}</dd>
            <dd aria-hidden className="track">
              <span data-status={status} style={{ width: (100 * count / total) + '%' }} />
            </dd>
          </div>
        })}
      </dl>}
  </section>
}

function AccountsSummary({ accounts }) {
  return <section className="panel">
    <h2>Comptes par rôle</h2>
    <p className="muted">Comptes actifs sur l’ensemble des comptes</p>
    {accounts.map(({ role, active, total }) => <div key={role} className="row entry">
      <span>{role}</span><strong>{active} sur {total}</strong>
    </div>)}
    <a className="more" href="/admin/comptes">Gérer les comptes</a>
  </section>
}

function Requests({ items, staff }) {
  return <section className="panel">
    <h2>{staff ? 'File de traitement' : 'Dernières demandes'}</h2>
    {!items.length && <p className="muted">{staff
      ? 'Aucune demande à traiter pour vos habilitations.' : 'Vous n’avez déposé aucune demande.'}</p>}
    {items.map(item => <div className="row entry" key={item.id}>
      <div>
        <strong>{item.label}</strong><br />
        <time dateTime={item.created_at}>{dateTime(item.created_at)}</time>
      </div>
      <span className="badge" data-state={item.status}>{item.status}</span>
    </div>)}
    <a className="more" href={staff ? '/traitement' : '/demandes'}>
      {staff ? 'Ouvrir le traitement' : 'Accéder à mes demandes'}
    </a>
  </section>
}

function Announcements({ items }) {
  return <section className="panel">
    <h2>Dernières annonces</h2>
    {!items.length && <p className="muted">Aucune annonce publiée pour votre espace.</p>}
    {items.map(item => <div key={item.id} className="entry announcement-card">
      <div className="row">
        <span className="badge">{item.category}</span>
        <time dateTime={item.published_at}>{dateTime(item.published_at)}</time>
      </div>
      <AnnouncementTitle item={item} heading="h3" />
      <p className="copy">{item.body}</p>
    </div>)}
    <a className="more" href="/annonces">Toutes les annonces</a>
  </section>
}

function Teaching({ groups }) {
  return <section className="panel">
    <h2>Mes cours et groupes</h2>
    {!groups.length && <p className="muted">Aucun groupe attribué pour le moment.</p>}
    {groups.map(group => <div key={group.id} className="entry row">
      <div><strong>{group.course}</strong><br />{group.name}</div>
      <span className="badge">{group.resource_count} ressource{group.resource_count > 1 && 's'}</span>
    </div>)}
    <a className="more" href="/cours">Accéder aux ressources</a>
  </section>
}

function Overview({ role, data, unread }) {
  const teacher = role === 'Enseignant'
  const admin = role === 'Administrateur'
  const staff = role === 'Agent administratif'
  const counts = data.requests_by_status
  const total = Object.values(counts).reduce((sum, n) => sum + n, 0)
  const pending = (counts['Soumise'] ?? 0) + (counts['En cours'] ?? 0)
  return <>
    <div className="metrics">
      {teacher
        ? <Shortcut href="/cours" icon={BookOpen} label="Mes groupes" value={data.groups.length} />
        : admin
        ? <Shortcut href="/admin/comptes" icon={Users} label="Comptes actifs"
            value={data.accounts.reduce((sum, account) => sum + account.active, 0)} />
        : <Shortcut href={staff ? '/traitement' : '/demandes'} icon={staff ? ClipboardList : Files}
            label={staff ? 'À traiter' : 'Mes demandes'} value={staff ? pending : total} />}
      <Shortcut href="/annonces" icon={Megaphone} label="Annonces publiées" value={data.announcement_count} />
      <Shortcut href="/notifications" icon={Bell} label="Notifications non lues" value={unread ?? data.unread_count} />
    </div>
    <div className="overview">
      {teacher ? <Teaching groups={data.groups} /> : <div>
        <Distribution counts={counts} total={total}
          title={admin ? 'Demandes du campus' : staff ? 'Demandes de mes services' : 'Mes demandes par état'} />
        {admin ? <AccountsSummary accounts={data.accounts} /> : <Requests items={data.requests} staff={staff} />}
      </div>}
      <Announcements items={data.announcements} />
    </div>
  </>
}

export default function Dashboard({ user, token, notices }) {
  const { data, busy, error, feedback, run } = usePortal(token, api => api('dashboard'))
  const setUnread = notices.setUnread
  useEffect(() => {
    if (data) setUnread(data.unread_count)
  }, [data, setUnread])
  return <div className="dashboard">
    <div className="welcome">
      <span>{user.role}</span>
      <h1>Tableau de bord</h1>
      <button disabled={busy} onClick={() => run()}>
        <RefreshCw size={16} aria-hidden />Actualiser
      </button>
    </div>
    {feedback}
    {!busy && !error && data && <Overview role={user.role} data={data} unread={notices.unread} />}
  </div>
}
