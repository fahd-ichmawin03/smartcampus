import { useCallback, useEffect, useRef, useState } from 'react'
import { portalError, portalRequest } from './usePortal'

export function useNotifications(token, path) {
  const [unread, setUnread] = useState(null)
  const [items, setItems] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const pending = useRef(null)
  const center = path === '/notifications'

  const refresh = useCallback(async (action, { background = false, opening = false } = {}) => {
    if (pending.current) {
      if (background || !pending.current.background) return
      pending.current.controller.abort()
    }
    const controller = new AbortController()
    pending.current = { controller, background }
    const { signal } = controller
    if (!background) {
      setBusy(true)
      setMessage('')
    }
    let saved = false
    try {
      if (action) {
        const endpoint = action === 'all' ? 'read-all' : action + '/read'
        await portalRequest(token, 'notifications/' + endpoint, 'PUT', undefined, signal)
        if (signal.aborted) return
        if (opening) {
          // The destination fetches the current count. Avoid reloading the inbox before leaving.
          setUnread(count => Math.max(0, count - 1))
          return true
        }
        saved = true
      }
      const result = await portalRequest(token, center ? 'notifications' : 'notifications/unread-count',
        'GET', undefined, signal)
      if (signal.aborted) return
      if (center) {
        setItems(result)
        setUnread(result.filter(item => !item.read_at).length)
        if (action) setMessage(action === 'all' ? 'Notifications marquées comme lues.' : 'Notification marquée comme lue.')
      } else setUnread(result.unread_count)
      setError('')
    } catch (e) {
      if (signal.aborted) return
      if (saved) {
        setItems(null)
        setUnread(null)
        setError('Lecture enregistrée. Actualisez pour retrouver vos notifications.')
      } else setError(portalError(e))
    } finally {
      if (!signal.aborted) {
        pending.current = null
        setBusy(false)
      }
    }
  }, [token, center])

  useEffect(() => {
    setItems(null)
    setBusy(false)
    setError('')
    setMessage('')
    // The dashboard loads its own count alongside its other metrics.
    if (path !== '/') refresh()
    const poll = () => {
      if (document.visibilityState === 'visible') refresh(null, { background: true })
    }
    const timer = setInterval(poll, 60000)
    document.addEventListener('visibilitychange', poll)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', poll)
      pending.current?.controller.abort()
      pending.current = null
    }
  }, [path, refresh])

  return { unread, setUnread, items, busy, error, message, refresh }
}
