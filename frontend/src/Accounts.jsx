import React from 'react'
import Integration from './Integration'
import { usePortal } from './usePortal'
import { roles } from './roles'

const agentRole = 'Agent administratif'

function RoleSelect({ initial = roles[0], label = 'Rôle' }) {
  return <select name="role" aria-label={label} defaultValue={initial}>
    {roles.map(role => <option key={role}>{role}</option>)}
  </select>
}

export default function Accounts({ token }) {
  const { data, busy, run, feedback } = usePortal(token, async api => {
    const [accounts, requestTypes] = await Promise.all([api('admin/accounts'), api('admin/request-types')])
    return { accounts, requestTypes }
  })

  function save(event, account) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    run(async api => {
      if (account) {
        await api('admin/accounts/' + account.id, 'PUT', {
          role: fields.get('role'), is_active: fields.get('active') === 'true',
        })
        return 'Compte mis à jour.'
      }
      await api('admin/accounts', 'POST', Object.fromEntries(fields))
      form.reset()
      return 'Compte créé.'
    })
  }

  function setPermission(account, type, enabled) {
    run(async api => {
      const code = encodeURIComponent(type.code)
      await api(`admin/accounts/${account.id}/request-permissions/${code}`, 'PUT', { enabled })
      return `${type.label} · ${account.email} · Habilitation ${enabled ? 'attribuée' : 'retirée'}.`
    })
  }

  return <section aria-labelledby="admin-title">
    <div className="row">
      <h1 id="admin-title">Gestion des comptes</h1>
      <button className="secondary" disabled={busy} onClick={() => run()}>Actualiser</button>
    </div>
    <Integration token={token} />
    <h2>Créer un compte</h2>
    <form className="panel account-form" onSubmit={event => save(event)}>
      <label>E-mail<input name="email" type="email" maxLength="254" required /></label>
      <label>Rôle <RoleSelect /></label>
      <label>Mot de passe initial (12 caractères min.)<input name="password" type="password" autoComplete="new-password" minLength="12" maxLength="1024" required /></label>
      <button disabled={busy}>Créer le compte</button>
    </form>
    {feedback}
    <h2>Comptes existants</h2>
    {data?.accounts.length === 0 && <p className="empty">Aucun compte.</p>}
    {data?.accounts.map(account => <div className="panel" key={account.id}>
      <form key={[account.role, account.is_active].join(':')} onSubmit={event => save(event, account)}>
        <fieldset className="account-form"><legend>{account.email}</legend>
          <label>Rôle <RoleSelect initial={account.role} label={'Rôle de ' + account.email} /></label>
          <label>État <select aria-label={'État de ' + account.email} name="active" defaultValue={String(account.is_active)}>
            <option value="true">Actif</option><option value="false">Désactivé</option>
          </select></label>
          <button disabled={busy}>Enregistrer</button>
        </fieldset>
      </form>
      {account.role === agentRole && data.requestTypes.length > 0 && (
        <fieldset disabled={busy}>
          <legend>Habilitations de {account.email}</legend>
          {data.requestTypes.map(type => (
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
  </section>
}
