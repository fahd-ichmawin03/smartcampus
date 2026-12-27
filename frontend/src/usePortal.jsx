import React, { useEffect, useState } from 'react'

export function dateTime(value) {
  return new Date(value).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}

export async function portalRequest(token, path, method = 'GET', body, signal) {
  const file = body instanceof File
  const multipart = body instanceof FormData
  const response = await fetch('/api/' + path, {
    method, signal, cache: 'no-store',
    headers: {
      Authorization: 'Bearer ' + token,
      ...(!multipart && { 'Content-Type': file ? body.type : 'application/json' }),
      ...(file && { 'X-Filename': encodeURIComponent(body.name) }),
    },
    body: file || multipart ? body : body && JSON.stringify(body),
  })
  if (response.status === 401 || response.status === 403) {
    window.location.replace('/')
    throw new Error('Session indisponible.')
  }
  if (!response.ok) {
    const { detail } = await response.json()
    throw new Error(typeof detail === 'string' ? detail : 'Vérifiez les champs du formulaire.')
  }
  if (response.headers.get('Content-Disposition')?.startsWith('attachment') ||
      response.headers.get('Content-Type')?.startsWith('text/calendar')) return response.blob()
  if (response.status !== 204) return response.json()
}

export function portalError(error) {
  return error instanceof TypeError || error instanceof SyntaxError
    ? 'Service indisponible. Vérifiez votre connexion et réessayez.' : error.message
}

export function usePortal(token, load) {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const api = (path, method, body) => portalRequest(token, path, method, body)

  async function run(action) {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      if (action) setMessage(await action(api))
      setData(await load(api))
    } catch (e) {
      setError(portalError(e))
    } finally { setBusy(false) }
  }

  useEffect(() => { run() }, [token])

  const feedback = <>
    {busy && <p className="loading" role="status">Chargement…</p>}
    {message && <p role="status">{message}</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </>
  return { data, busy, error, run, feedback, clearError: () => setError('') }
}
