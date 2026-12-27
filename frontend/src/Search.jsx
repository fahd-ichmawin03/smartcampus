import React, { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Copy, RotateCcw, Search, SlidersHorizontal } from 'lucide-react'
import { portalError, portalRequest } from './usePortal'
import './search.css'

const campusTime = new Intl.DateTimeFormat('fr-FR', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Casablanca',
})

export function CampusTime({ value }) {
  return value && <time dateTime={value}>{campusTime.format(new Date(value))}</time>
}

const defaults = { q: '', category: '', status: '', start: '', end: '', sort: 'recent', size: 5, page: 1 }
const requestStates = ['Soumise', 'En cours', 'En attente de précision', 'Complétée', 'Rejetée']
const articleStates = ['Brouillon', 'Publiée', 'Archivée']

export function useSearch(token, scope, onChange, itemId) {
  const [params, setParams] = useState(defaults)
  const [revision, refresh] = useState(0)
  const [response, setResponse] = useState(null)
  const top = useRef(null)
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== ''))
  if (itemId) query.set('item_id', itemId)
  const path = 'search/' + scope + '?' + query
  const key = revision + ':' + path
  const invalid = Boolean(params.start && params.end && params.start > params.end)
  const current = response?.key === key ? response : null
  const result = current?.result
  const error = invalid ? 'La date de fin ne peut pas précéder la date de début.' : current?.error

  useEffect(() => {
    if (!scope || invalid) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const result = await portalRequest(token, path, 'GET', undefined, controller.signal)
        if (!controller.signal.aborted) setResponse({ result, key, scope })
      } catch (e) {
        if (!controller.signal.aborted) setResponse({ error: portalError(e), key, scope })
      }
    }, 200)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [token, path, key, scope, invalid])

  function change(patch) {
    onChange?.()
    setParams(previous => ({ ...previous, page: 1, snapshot: '', ...patch }))
  }

  function reset() {
    change(defaults)
    refresh(n => n + 1)
  }

  function reload() {
    setParams(previous => ({ ...previous, snapshot: '' }))
    refresh(n => n + 1)
  }

  function go(page) {
    change({ page, snapshot: result.snapshot })
    top.current?.focus({ preventScroll: true })
    top.current?.scrollIntoView({ block: 'start' })
  }

  const categories = response?.scope === scope ? response.result?.categories ?? [] : []
  return { scope, top, params, change, reset, reload, go, result, error, categories }
}

export function SearchBar({ search, disabled }) {
  const { scope, top, params, result, error, categories, change, reset } = search
  const [expanded, expand] = useState(false)
  const requests = scope === 'requests' || scope === 'processing'
  const states = requests ? requestStates : articleStates
  const active = [params.category, params.status, params.start, params.end].filter(Boolean).length
  const field = name => ({ value: params[name], onChange: e => change({ [name]: e.target.value }) })
  const hint = requests
    ? 'Référence, type, description' + (scope === 'processing' ? ', e-mail' : '')
    : 'Titre, contenu ou catégorie'

  return <section className="service-search" aria-label="Recherche et filtres" ref={top} tabIndex="-1">
    <fieldset disabled={disabled} className="search-panel">
      <div className="search-tools">
        <label className="query-field">
          <Search aria-hidden size={20} />
          <input type="search" maxLength="160" placeholder={hint}
            aria-label={requests ? 'Rechercher une demande' : 'Rechercher une annonce'} {...field('q')} />
        </label>
        <button type="button" className="secondary" aria-controls="more-filters" aria-expanded={expanded}
          onClick={() => expand(!expanded)}>
          <SlidersHorizontal aria-hidden size={18} />Filtres{active > 0 && ' (' + active + ')'}
        </button>
        <select aria-label="Trier par date" {...field('sort')}>
          <option value="recent">Plus récents</option>
          <option value="oldest">Plus anciens</option>
        </select>
      </div>
      <div id="more-filters" hidden={!expanded}>
        <div className="search-fields">
          <label>{requests ? 'Type de demande' : 'Catégorie'}
            <select {...field('category')}>
              <option value="">{requests ? 'Tous les types' : 'Toutes les catégories'}</option>
              {categories.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
              {params.category && !categories.some(c => c.id === params.category) &&
                <option value={params.category}>Sélection indisponible</option>}
            </select>
          </label>
          {scope !== 'announcements' && <label>Statut
            <select {...field('status')}>
              <option value="">Tous les statuts</option>
              {states.map(s => <option key={s}>{s}</option>)}
            </select>
          </label>}
          <label>Du<input type="date" {...field('start')} /></label>
          <label>Au<input type="date" {...field('end')} /></label>
        </div>
        <p className="muted">{requests ? 'Date de dépôt' : 'Date de publication ou, à défaut, de création'} · Jours inclus, heure de Casablanca</p>
      </div>
    </fieldset>
    <div className="row search-count">
      <span aria-live="polite">{result
        ? result.total + (result.total === 1 ? ' résultat' : ' résultats')
        : !error && 'Recherche…'}</span>
      {(active > 0 || params.q || params.sort !== 'recent') &&
        <button type="button" className="secondary" disabled={disabled} onClick={reset}>
          <RotateCcw aria-hidden size={16} />Réinitialiser
        </button>}
    </div>
    {error && <p role="alert">{error}</p>}
    {result?.total === 0 && <p className="empty">{requests
      ? 'Aucune demande ne correspond à cette sélection.'
      : 'Aucune annonce ne correspond à cette sélection.'}</p>}
  </section>
}

export function Pagination({ search, disabled }) {
  const { result, go, change } = search
  if (!result || result.total <= 5) return null
  return <nav className="pagination" aria-label="Pages des résultats">
    <select aria-label="Résultats par page" value={result.size} disabled={disabled}
      onChange={e => change({ size: Number(e.target.value) })}>
      {[5, 10, 20].map(size => <option key={size} value={size}>{size} par page</option>)}
    </select>
    <div>
      <button className="secondary" aria-label="Page précédente" disabled={disabled || result.page === 1}
        onClick={() => go(result.page - 1)}><ChevronLeft aria-hidden /></button>
      <span aria-live="polite">Page {result.page} sur {result.pages}</span>
      <button className="secondary" aria-label="Page suivante" disabled={disabled || result.page === result.pages}
        onClick={() => go(result.page + 1)}><ChevronRight aria-hidden /></button>
    </div>
  </nav>
}

export function CopyButton({ text, label }) {
  const [message, setMessage] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setMessage('Copié')
    } catch {
      setMessage('Copie indisponible')
    }
  }
  return <button type="button" className="secondary copy-action" onClick={copy} aria-live="polite">
    <Copy size={16} aria-hidden />{message || label}
  </button>
}
