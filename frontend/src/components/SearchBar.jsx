import { useEffect, useId, useRef, useState } from 'react'
import { searchTitles } from '../api.js'
import { initials } from '../format.js'

export default function SearchBar({
  onSelect,
  placeholder = 'Search a movie, show, or franchise…',
  compact = false,
  autoFocus = false,
}) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [status, setStatus] = useState('idle')
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const rootRef = useRef(null)
  const inputRef = useRef(null)
  const listId = useId()

  useEffect(() => {
    const term = query.trim()
    if (term.length < 2) {
      setResults([])
      setStatus('idle')
      setOpen(false)
      return undefined
    }

    const controller = new AbortController()
    setStatus('loading')
    setError('')
    // Drop stale hits so a fast click can never open the previous query's title.
    setResults([])
    setActive(-1)

    const timer = window.setTimeout(async () => {
      try {
        const data = await searchTitles(term, controller.signal)
        setResults(data.results || [])
        setStatus('done')
        setOpen(true)
        setActive(-1)
      } catch (err) {
        if (err.name === 'AbortError') return
        setError(err.message)
        setStatus('error')
        setOpen(true)
      }
    }, 350)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query])

  useEffect(() => {
    function handleOutside(event) {
      if (rootRef.current && !rootRef.current.contains(event.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  function choose(item) {
    onSelect(item)
    setQuery('')
    setResults([])
    setOpen(false)
    setActive(-1)
    inputRef.current?.blur()
  }

  function handleKeyDown(event) {
    if (event.key === 'Escape') {
      setOpen(false)
      inputRef.current?.blur()
      return
    }
    if (!open || results.length === 0) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActive((current) => (current + 1) % results.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActive((current) => (current <= 0 ? results.length - 1 : current - 1))
    } else if (event.key === 'Enter') {
      event.preventDefault()
      choose(results[active >= 0 ? active : 0])
    }
  }

  const showPanel = open && query.trim().length >= 2
  const activeOption = active >= 0 ? `${listId}-opt-${active}` : undefined

  return (
    <div className={`search ${compact ? 'search--compact' : ''}`} ref={rootRef}>
      <div className="search__field">
        <svg className="search__icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <circle cx="8.5" cy="8.5" r="5.5" stroke="currentColor" strokeWidth="1.75" />
          <path d="M12.6 12.6 17 17" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
        </svg>
        <input
          ref={inputRef}
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onFocus={() => (results.length > 0 || status === 'error') && setOpen(true)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          aria-label="Search movies, shows, and franchises"
          role="combobox"
          aria-expanded={showPanel}
          aria-describedby={`${listId}-status`}
          aria-controls={listId}
          aria-activedescendant={activeOption}
          aria-autocomplete="list"
          autoFocus={autoFocus}
          autoComplete="off"
          spellCheck="false"
        />
        {status === 'loading' && <span className="search__spinner" aria-hidden="true" />}
        {query && (
          <button
            type="button"
            className="search__clear"
            onClick={() => {
              setQuery('')
              inputRef.current?.focus()
            }}
            aria-label="Clear search"
          >
            <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path
                d="M4 4l8 8M12 4l-8 8"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
            </svg>
          </button>
        )}
      </div>

      <span className="sr-only" id={`${listId}-status`} role="status">
        {status === 'loading'
          ? 'Searching TMDB'
          : status === 'done'
            ? `${results.length} results`
            : ''}
      </span>

      {showPanel && (
        <div className="search__panel" id={listId} role="listbox">
          {status === 'error' && (
            <p className="search__empty" role="presentation">
              {error}
            </p>
          )}
          {status === 'loading' && results.length === 0 && (
            <p className="search__empty" role="presentation">
              Searching TMDB…
            </p>
          )}
          {status === 'done' && results.length === 0 && (
            <p className="search__empty" role="presentation">
              No matches. Try the full title or a different spelling.
            </p>
          )}
          {results.map((item, index) => (
            <button
              type="button"
              key={`${item.media_type}-${item.id}`}
              id={`${listId}-opt-${index}`}
              className={`search__option ${index === active ? 'is-active' : ''}`}
              role="option"
              aria-selected={index === active}
              onMouseEnter={() => setActive(index)}
              onClick={() => choose(item)}
            >
              {item.poster_url ? (
                <img src={item.poster_url} alt="" loading="lazy" />
              ) : (
                <span className="search__poster-fallback">{initials(item.title)}</span>
              )}
              <span className="search__meta">
                <strong>{item.title}</strong>
                <span>
                  {item.year || '—'}, {item.media_type === 'tv' ? 'TV series' : 'film'}
                  {item.rating ? `, ${item.rating.toFixed(1)}/10` : ''}
                </span>
              </span>
            </button>
          ))}
          {status === 'done' && results.length > 0 && (
            <p className="search__foot" role="presentation">
              ↑↓ to browse · Enter to open
            </p>
          )}
        </div>
      )}
    </div>
  )
}
