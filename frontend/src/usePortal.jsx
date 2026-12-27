import React, { useEffect, useState } from 'react'

export function dateTime(value) {
  return new Date(value).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}

export function usePortal(token, load) {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  async function api(path, method = 'GET', body) {
    const response = await fetch('/api/' + path, {
      method, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: body && JSON.stringify(body),
    })
    if (response.status === 401 || response.status === 403) {
      window.location.replace('/')
      throw new Error('Session indisponible.')
    }
    if (!response.ok) {
      const { detail } = await response.json()
      throw new Error(typeof detail === 'string' ? detail : 'Vérifiez les champs du formulaire.')
    }
    if (response.status !== 204) return response.json()
  }

  async function run(action) {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      if (action) setMessage(await action(api))
      setData(await load(api))
    } catch (e) {
      setError(e instanceof TypeError || e instanceof SyntaxError
        ? 'Service indisponible. Vérifiez votre connexion et réessayez.' : e.message)
    } finally { setBusy(false) }
  }

  useEffect(() => { run() }, [token])

  const feedback = <>
    {busy && <p className="loading" role="status">Chargement…</p>}
    {message && <p role="status">{message}</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </>
  return { data, busy, error, run, feedback }
}
