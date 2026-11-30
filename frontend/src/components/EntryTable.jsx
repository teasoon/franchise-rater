import { useMemo, useState } from 'react'
import { formatRuntime, ratingBand } from '../format.js'

const COLUMNS = [
  { key: 'title', label: 'Title', numeric: false },
  { key: 'year', label: 'Year', numeric: true },
  { key: 'rating', label: 'Rating', numeric: true },
  { key: 'vote_count', label: 'Votes', numeric: true },
  { key: 'runtime', label: 'Runtime', numeric: true },
]

function valueFor(entry, key) {
  switch (key) {
    case 'title':
      return entry.title || ''
    case 'year':
      return entry.year
    case 'rating':
      return entry.rating
    case 'vote_count':
      return entry.vote_count
    case 'runtime':
      return entry.runtime
    default:
      return null
  }
}

function sortEntries(entries, { key, dir }) {
  if (!key) return entries
  const factor = dir === 'asc' ? 1 : -1
  return [...entries].sort((a, b) => {
    const av = valueFor(a, key)
    const bv = valueFor(b, key)
    // Missing values always sink to the bottom, whichever direction is active.
    if (av == null && bv == null) return 0
    if (av == null) return 1
    if (bv == null) return -1
    if (typeof av === 'string') return av.localeCompare(bv) * factor
    return (av - bv) * factor
  })
}

export default function EntryTable({ entries, stats }) {
  const bestId = stats.best_entry?.id
  const worstId = stats.worst_entry?.id
  const [sort, setSort] = useState({ key: '', dir: 'asc' })

  const ordered = useMemo(() => sortEntries(entries, sort), [entries, sort])

  function toggle(key) {
    setSort((current) =>
      current.key === key
        ? { key, dir: current.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: 'asc' },
    )
  }

  function ariaSort(key) {
    if (sort.key !== key) return 'none'
    return sort.dir === 'asc' ? 'ascending' : 'descending'
  }

  return (
    <section className="panel table-panel">
      <div className="panel__head">
        <div>
          <p className="panel__label">Every entry</p>
          <h2>Running order</h2>
        </div>
        <p className="muted">
          {sort.key ? 'Sorted by your pick' : 'Release order'}, click a column to sort
        </p>
      </div>
      <div className="table-wrap">
        <table>
          <caption className="sr-only">
            {entries.length} {entries.length === 1 ? 'entry' : 'entries'} in this franchise
          </caption>
          <thead>
            <tr>
              <th scope="col" className="cell-index">
                <span className="sr-only">Row</span>
              </th>
              {COLUMNS.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  className={column.numeric ? 'num' : undefined}
                  aria-sort={ariaSort(column.key)}
                >
                  <button type="button" className="th-sort" onClick={() => toggle(column.key)}>
                    {column.label}
                    <span className="th-sort__icon" aria-hidden="true">
                      {sort.key === column.key ? (sort.dir === 'asc' ? '↑' : '↓') : '↕'}
                    </span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ordered.map((entry, index) => (
              <tr key={entry.id}>
                <td className="cell-index">{String(index + 1).padStart(2, '0')}</td>
                <td className="cell-title">
                  {entry.letterboxd_url ? (
                    <a href={entry.letterboxd_url} target="_blank" rel="noreferrer">
                      {entry.title}
                    </a>
                  ) : (
                    entry.title
                  )}
                  {entry.id === bestId && <span className="mark mark--best">best</span>}
                  {entry.id === worstId && entries.length > 1 && (
                    <span className="mark mark--worst">weakest</span>
                  )}
                </td>
                <td className="num">{entry.year ?? '—'}</td>
                <td className="num">
                  {entry.rating != null ? (
                    <span className="rating-cell">
                      <span
                        className={`rating-bar rating-bar--${ratingBand(entry.rating)}`}
                        style={{ '--rating': `${(entry.rating / 10) * 100}%` }}
                        aria-hidden="true"
                      />
                      {entry.rating.toFixed(1)}
                    </span>
                  ) : (
                    '—'
                  )}
                </td>
                <td className="num">
                  {entry.vote_count ? entry.vote_count.toLocaleString() : '—'}
                </td>
                <td className="num">
                  {formatRuntime(entry.runtime)}
                  {entry.episode_count ? (
                    <span className="muted">, {entry.episode_count} eps</span>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
