import { useEffect, useState } from 'react'
import { getFranchise } from '../api.js'
import {
  formatNumber,
  formatRuntime,
  initials,
  ratingBand,
  trendLabel,
  vibeFor,
} from '../format.js'
import useCountUp from '../useCountUp.js'
import CompareBar from './CompareBar.jsx'
import EntryTable from './EntryTable.jsx'
import RuntimeScatter from './RuntimeScatter.jsx'
import TrendLine from './TrendLine.jsx'

function AnimatedValue({ value, digits = 2, suffix = '' }) {
  const animated = useCountUp(value)
  if (value == null) return <>—</>
  return (
    <>
      {formatNumber(animated, digits)}
      {suffix}
    </>
  )
}

function StatsStrip({ stats }) {
  const band = ratingBand(stats.weighted_average_rating)
  return (
    <dl className="stats">
      <div className={`stat-card stat-card--${band}`}>
        <dt>Weighted rating</dt>
        <dd>
          <AnimatedValue value={stats.weighted_average_rating} suffix="/10" />
        </dd>
        <span className="stat-card__spark" aria-hidden="true" />
      </div>
      <div className="stat-card stat-card--runtime">
        <dt>Total runtime</dt>
        <dd>
          {stats.total_runtime_minutes ? (
            <AnimatedValue value={stats.total_runtime_hours} digits={1} suffix="h" />
          ) : (
            '—'
          )}
        </dd>
        <span className="stat-card__spark" aria-hidden="true" />
      </div>
      <div className="stat-card stat-card--density" title="Weighted rating divided by total hours of runtime">
        <dt>Rating per hour</dt>
        <dd>
          <AnimatedValue value={stats.rating_per_hour} />
        </dd>
        <span className="stat-card__spark" aria-hidden="true" />
      </div>
      <div className={`stat-card stat-card--trend-${stats.trend}`}>
        <dt>Trend</dt>
        <dd className={`trend trend--${stats.trend}`}>{trendLabel(stats.trend)}</dd>
        <span className="stat-card__spark" aria-hidden="true" />
      </div>
      <div className="stat-card stat-card--count">
        <dt>Entries</dt>
        <dd>
          <AnimatedValue value={stats.entry_count} digits={0} />
        </dd>
        <span className="stat-card__spark" aria-hidden="true" />
      </div>
    </dl>
  )
}

function ScoreRing({ rating }) {
  if (rating == null) return null
  const pct = Math.max(0, Math.min(100, rating * 10))
  return (
    <div
      className={`score-ring score-ring--${ratingBand(rating)}`}
      style={{ '--pct': `${pct}%` }}
      role="img"
      aria-label={`Weighted rating ${rating.toFixed(1)} out of 10`}
    >
      <span className="score-ring__inner" aria-hidden="true">
        <strong>{rating.toFixed(1)}</strong>
        <small>/10</small>
      </span>
    </div>
  )
}

function LoadingState() {
  return (
    <div className="loading-state" aria-busy="true" aria-live="polite">
      <div className="loading-state__head">
        <div className="skeleton skeleton--poster" />
        <div className="loading-state__lines">
          <div className="skeleton skeleton--title" />
          <div className="skeleton skeleton--line skeleton--short" />
          <p className="loading-state__label">Rolling the numbers…</p>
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

  const [compareData, setCompareData] = useState(null)
  const [compareError, setCompareError] = useState('')

  const compareIsSelf = Boolean(
    compare &&
      compare.media_type === selection.media_type &&
      compare.id === selection.id,
  )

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
    if (!compare || compareIsSelf) {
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
  }, [compare, compareIsSelf])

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
        <section className="panel error-panel" aria-live="assertive">
          <p className="eyebrow">Something went wrong</p>
          <h2>Couldn't load that title</h2>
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

  const unit = franchise.media_type === 'tv' ? 'season' : 'film'
  const entryLabel = `${franchise.entries.length} ${unit}${
    franchise.entries.length === 1 ? '' : 's'
  }`
  const kind = franchise.media_type === 'tv' ? 'TV series' : 'Film'
  const vibe = vibeFor(franchise.stats)
  const runtime = formatRuntime(franchise.stats.total_runtime_minutes)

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
            {entryLabel}
            {franchise.stats.total_runtime_minutes ? ` · ${runtime}` : ''}
          </p>
          <p className="vibe">
            <span className="vibe__emoji" aria-hidden="true">
              {vibe.emoji}
            </span>
            {vibe.label}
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
        <ScoreRing rating={franchise.stats.weighted_average_rating} />
      </header>

      <StatsStrip stats={franchise.stats} />

      <RuntimeScatter primary={franchise} compare={compareData} />

      <TrendLine entries={franchise.entries} />

      <CompareBar compare={compare} onSelect={onCompare} onClear={onClearCompare} />
      {compareIsSelf && (
        <p className="inline-error">That's already on the plot — pick a different franchise.</p>
      )}
      {compareError && <p className="inline-error">Compare failed: {compareError}</p>}

      <EntryTable entries={franchise.entries} stats={franchise.stats} />
    </div>
  )
}
