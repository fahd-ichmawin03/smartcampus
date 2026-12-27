import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Brand, Portal } from './Portal'

const sessionKey = 'smartcampus.session'
const unavailable = 'Le service de connexion est indisponible. Réessayez dans un instant.'

function App() {
  const [user, setUser] = useState(null)
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')

  async function loadAccount(token) {
    const response = await fetch('/api/me', {
      headers: { Authorization: `Bearer ${token}` },
      cache: 'no-store',
    })
    if (response.status === 401) {
      sessionStorage.removeItem(sessionKey)
      setUser(null)
      setMessage('Votre session a expiré. Veuillez vous reconnecter.')
      return
    }
    if (!response.ok) throw new Error()
    setUser(await response.json())
  }

  async function restore() {
    setBusy(true)
    setMessage('')
    try {
      const token = sessionStorage.getItem(sessionKey)
      if (token) await loadAccount(token)
    } catch {
      setMessage(unavailable)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    restore()
    // Revalidate before showing a document restored from the browser's back/forward cache.
    function onPageShow(event) {
      if (event.persisted) window.location.reload()
    }
    window.addEventListener('pageshow', onPageShow)
    return () => window.removeEventListener('pageshow', onPageShow)
  }, [])

  async function login(event) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    setMessage('')
    setBusy(true)
    try {
      const response = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: fields.get('email'), password: fields.get('password') }),
      })
      if (response.status === 401) {
        setMessage('Mot de passe ou e-mail incorrect.')
        return
      }
      if (!response.ok) throw new Error()
      const { access_token: token } = await response.json()
      sessionStorage.setItem(sessionKey, token)
      await loadAccount(token)
    } catch {
      setMessage(unavailable)
    } finally {
      setBusy(false)
    }
  }

  async function logout() {
    setBusy(true)
    setMessage('')
    try {
      const response = await fetch('/api/logout', {
        method: 'POST',
        headers: { Authorization: `Bearer ${sessionStorage.getItem(sessionKey)}` },
      })
      if (!response.ok && response.status !== 401) throw new Error()
      sessionStorage.removeItem(sessionKey)
      setUser(null)
    } catch {
      setMessage('Déconnexion impossible. Vérifiez votre connexion et réessayez.')
    } finally {
      setBusy(false)
    }
  }

  if (user) return <Portal user={user} token={sessionStorage.getItem(sessionKey)}
    busy={busy} logout={logout} message={message} />

  if (busy && sessionStorage.getItem(sessionKey)) {
    return <main className="session-check">
      <p role="status" className="loading">Vérification de votre session…</p>
    </main>
  }

  return <main className="login">
    <section>
      <Brand />
      <h1>Connexion</h1>
      {sessionStorage.getItem(sessionKey) ? (
        <button onClick={restore}>Réessayer</button>
      ) : (
        <form onSubmit={login}>
          <label htmlFor="email">E-mail</label>
          <input id="email" name="email" type="email" autoComplete="username" maxLength="254" required />
          <label htmlFor="password">Mot de passe</label>
          <input id="password" name="password" type="password" autoComplete="current-password" maxLength="1024" required />
          <button disabled={busy}>{busy ? 'Connexion…' : 'Se connecter'}</button>
        </form>
      )}
      {message && <p role="alert">{message}</p>}
    </section>
  </main>
}

createRoot(document.getElementById('root')).render(<App />)
