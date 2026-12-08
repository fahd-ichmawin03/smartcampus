import React, { useEffect, useState } from 'react'

const agentRole = 'Agent administratif'
const roles = ['Étudiant', agentRole, 'Administrateur']

function RoleSelect({ initial = roles[0], label = 'Rôle' }) {
  return <select name="role" aria-label={label} defaultValue={initial}>
    {roles.map(role => <option key={role}>{role}</option>)}
  </select>
}

export default function Accounts({ token }) {
  const [accounts, setAccounts] = useState([])
  const [requestTypes, setRequestTypes] = useState([])
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')

  async function request(path = '/accounts', method = 'GET', data) {
    const response = await fetch('/api/admin' + path, {
      method, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: data && JSON.stringify(data),
    })
    if (response.status === 401 || response.status === 403) {
      window.location.replace('/')
      throw new Error('Session indisponible.')
    }
    if (!response.ok) {
      const error = await response.json()
      throw new Error(typeof error.detail === 'string' ? error.detail : 'Données invalides.')
    }
    if (response.status !== 204) return response.json()
  }

  async function refresh() { setAccounts(await request()) }

  useEffect(() => {
    Promise.all([refresh(), request('/request-types').then(setRequestTypes)])
      .catch(error => setMessage(error.message))
      .finally(() => setBusy(false))
  }, [token])

  async function save(event, account) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    setBusy(true)
    setMessage('')
    try {
      if (account) {
        await request('/accounts/' + account.id, 'PUT', { role: fields.get('role'), is_active: fields.get('active') === 'true' })
      } else {
        await request('/accounts', 'POST', Object.fromEntries(fields))
        form.reset()
      }
      await refresh()
      setMessage(account ? 'Compte mis à jour.' : 'Compte créé.')
    } catch (error) { setMessage(error.message) }
    finally { setBusy(false) }
  }

  async function setPermission(account, type, enabled) {
    setBusy(true)
    setMessage('')
    try {
      await request(`/accounts/${account.id}/request-permissions/${encodeURIComponent(type.code)}`, 'PUT', { enabled })
      setAccounts(current => current.map(item => {
        if (item.id !== account.id) return item
        const permissions = item.request_permissions.filter(code => code !== type.code)
        if (enabled) permissions.push(type.code)
        return { ...item, request_permissions: permissions }
      }))
      setMessage(`${type.label} · ${account.email} · Habilitation ${enabled ? 'attribuée' : 'retirée'}.`)
    } catch (error) { setMessage(error.message) }
    finally { setBusy(false) }
  }

  return <main><section aria-labelledby="admin-title">
    <p><a href="/">Retour à mon espace</a></p>
    <h1 id="admin-title">Gestion des comptes</h1>
    <h2>Créer un compte</h2>
    <form onSubmit={event => save(event)}>
      <label>E-mail<input name="email" type="email" maxLength="254" required /></label>
      <label>Rôle <RoleSelect /></label>
      <label>Mot de passe initial<input name="password" type="password" autoComplete="new-password" minLength="12" maxLength="1024" required /></label>
      <button disabled={busy}>Créer le compte</button>
    </form>
    <p role="status">{message}</p>
    <h2>Comptes existants</h2>
    {accounts.map(account => <div key={account.id}>
      <form key={[account.role, account.is_active].join(':')} onSubmit={event => save(event, account)}>
        <fieldset><legend>{account.email}</legend>
          <label>Rôle <RoleSelect initial={account.role} label={'Rôle de ' + account.email} /></label>
          <label>État <select name="active" defaultValue={String(account.is_active)}>
            <option value="true">Actif</option><option value="false">Désactivé</option>
          </select></label>
          <button disabled={busy}>Enregistrer</button>
        </fieldset>
      </form>
      {account.role === agentRole && requestTypes.length > 0 && (
        <fieldset disabled={busy}>
          <legend>Habilitations de {account.email}</legend>
          {requestTypes.map(type => (
            <label className="request-permission" key={type.code}>
              <input
                type="checkbox"
                checked={account.request_permissions.includes(type.code)}
                onChange={event => setPermission(account, type, event.target.checked)}
              />
              {type.label}
            </label>
          ))}
        </fieldset>
      )}
    </div>)}
  </section></main>
}
