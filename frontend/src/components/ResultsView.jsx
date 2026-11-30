import { useEffect, useState } from 'react'
import { getFranchise, getVerdict, getHealth } from '../api.js'
import { formatNumber, initials, trendLabel } from '../format.js'
import CompareBar from './CompareBar.jsx'
import EntryTable from './EntryTable.jsx'
import RuntimeScatter from './RuntimeScatter.jsx'
import TrendLine from './TrendLine.jsx'
import VerdictCard from './VerdictCard.jsx'

function StatsStrip({ stats }) {
  return (
    <dl className="stats">
      <div>
        <dt>Weighted rating</dt>
        <dd>
          {stats.weighted_average_rating != null
            ? `${formatNumber(stats.weighted_average_rating)}/10`
            : '—'}
        </dd>
      </div>
      <div>
        <dt>Total runtime</dt>
        <dd>{stats.total_runtime_minutes ? `${formatNumber(stats.total_runtime_hours, 1)}h` : '—'}</dd>
      </div>
      <div title="Weighted rating divided by total hours of runtime">
        <dt>Rating per hour</dt>
        <dd>{formatNumber(stats.rating_per_hour)}</dd>
      </div>
      <div>
        <dt>Trend</dt>
        <dd className={`trend trend--${stats.trend}`}>{trendLabel(stats.trend)}</dd>
      </div>
      <div>
        <dt>Entries</dt>
        <dd>{stats.entry_count}</dd>
      </div>
    </dl>
  )
}

function LoadingState() {
  return (
    <div className="loading-state" aria-busy="true">
      <div className="loading-state__head">
        <div className="skeleton skeleton--poster" />
        <div className="loading-state__lines">
          <div className="skeleton skeleton--title" />
          <div className="skeleton skeleton--line skeleton--short" />
        </div>
      </div>
      <div className="loading-state__stats">
        <div className="skeleton skeleton--stat" />
        <div className="skeleton skeleton--stat" />
        <div className="skeleton skeleton--stat" />
      </div>
      <div className="skeleton skeleton--panel" />
    </div>
  )
}

export default function ResultsView({ selection, compare, onCompare, onClearCompare, onBack }) {
  const [franchise, setFranchise] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  const [verdict, setVerdict] = useState(null)
  const [verdictStatus, setVerdictStatus] = useState('loading')
  const [verdictError, setVerdictError] = useState('')
  const [verdictAttempt, setVerdictAttempt] = useState(0)
  const [verdictDisabled, setVerdictDisabled] = useState(false)

  const [compareData, setCompareData] = useState(null)
  const [compareError, setCompareError] = useState('')

  const [anthropicConfigured, setAnthropicConfigured] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    getHealth(controller.signal)
      .then((data) => setAnthropicConfigured(Boolean(data?.anthropic_configured)))
      .catch(() => setAnthropicConfigured(false))
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setStatus('loading')
    setError('')
    setFranchise(null)

    getFranchise(selection.media_type, selection.id, controller.signal)
      .then((data) => {
        setFranchise(data)
        setStatus('ready')
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        setError(err.message)
        setStatus('error')
      })

    return () => controller.abort()
  }, [selection.media_type, selection.id, attempt])

  useEffect(() => {
    if (!franchise) return undefined
    if (anthropicConfigured === null) return undefined
    if (!anthropicConfigured) {
      setVerdictDisabled(true)
      setVerdictStatus('ready')
      return undefined
    }
    const controller = new AbortController()
    setVerdict(null)
    setVerdictStatus('loading')
    setVerdictError('')
    setVerdictDisabled(false)

    getVerdict(franchise, controller.signal)
      .then((data) => {
        setVerdict(data)
        setVerdictStatus('ready')
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        setVerdictError(err.message)
        setVerdictStatus('error')
      })

    return () => controller.abort()
  }, [franchise, verdictAttempt, anthropicConfigured])

  useEffect(() => {
    if (!compare) {
      setCompareData(null)
      setCompareError('')
      return undefined
    }
    const controller = new AbortController()
    setCompareData(null)
    setCompareError('')

    getFranchise(compare.media_type, compare.id, controller.signal)
      .then(setCompareData)
      .catch((err) => {
        if (err.name === 'AbortError') return
        setCompareError(err.message)
      })

    return () => controller.abort()
  }, [compare])

  if (status === 'loading') {
    return (
      <div className="results">
        <button type="button" className="back" onClick={onBack}>
          ← New search
        </button>
        <LoadingState />
      </div>
    )
  }

  if (status === 'error' || !franchise) {
    return (
      <div className="results">
        <button type="button" className="back" onClick={onBack}>
          ← New search
        </button>
        <section className="panel error-panel">
          <p className="eyebrow">Something went wrong</p>
          <h2>Couldn’t load that title</h2>
          <p className="muted">{error || 'Unknown error'}</p>
          <div className="error-panel__actions">
            <button type="button" className="button" onClick={() => setAttempt((n) => n + 1)}>
              Retry
            </button>
            <button type="button" className="button button--ghost" onClick={onBack}>
              Back to search
            </button>
          </div>
        </section>
      </div>
    )
  }

  const entryLabel = franchise.media_type === 'tv' ? 'seasons' : 'films'
  const kind = franchise.franchise
    ? 'Collection'
    : franchise.media_type === 'tv'
      ? 'TV series'
      : 'Film'

  return (
    <div className="results">
      <button type="button" className="back" onClick={onBack}>
        ← New search
      </button>

      <header className="title-block">
        {franchise.poster_url ? (
          <img
            className="title-block__poster"
            src={franchise.poster_url}
            alt={`${franchise.title} poster`}
          />
        ) : (
          <div className="title-block__poster title-block__fallback" aria-hidden="true">
            {initials(franchise.title)}
          </div>
        )}
        <div className="title-block__body">
          <p className="eyebrow">{kind}</p>
          <h1>
            {franchise.title}
            {franchise.year ? <span className="title-block__year"> {franchise.year}</span> : null}
          </h1>
          <p className="title-block__sub">
            {franchise.franchise ? `${franchise.franchise.name} · ` : ''}
            {franchise.entries.length} {entryLabel}
          </p>
          <div className="title-block__actions">
            <a
              className="button button--ghost"
              href={franchise.letterboxd_url}
              target="_blank"
              rel="noreferrer"
            >
              Letterboxd ↗
            </a>
            <span className="muted">Data from TMDB</span>
          </div>
        </div>
      </header>

      <StatsStrip stats={franchise.stats} />

      <div className="results__grid">
        <VerdictCard
          verdict={verdict}
          status={verdictStatus}
          error={verdictError}
          disabled={verdictDisabled}
          onRetry={() => setVerdictAttempt((n) => n + 1)}
        />
        <RuntimeScatter primary={franchise} compare={compareData} />
      </div>

      <TrendLine entries={franchise.entries} />

      <CompareBar compare={compare} onSelect={onCompare} onClear={onClearCompare} />
      {compareError && <p className="inline-error">Compare failed: {compareError}</p>}

      <EntryTable entries={franchise.entries} stats={franchise.stats} />
    </div>
  )
}
