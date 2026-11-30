import { useEffect, useState } from 'react'
import ResultsView from './components/ResultsView.jsx'
import SearchBar from './components/SearchBar.jsx'

const POPULAR_PICKS = [
  { id: 438631, media_type: 'movie', title: 'Dune', year: 2021 },
  { id: 238, media_type: 'movie', title: 'The Godfather', year: 1972 },
  {
    id: 120,
    media_type: 'movie',
    title: 'The Lord of the Rings: The Fellowship of the Ring',
    year: 2001,
  },
  { id: 1396, media_type: 'tv', title: 'Breaking Bad', year: 2008 },
  { id: 671, media_type: 'movie', title: "Harry Potter and the Sorcerer's Stone", year: 2001 },
]

function readSelectionFromUrl() {
  if (typeof window === 'undefined') return null
  const params = new URLSearchParams(window.location.search)
  const type = params.get('type')
  const id = Number(params.get('id'))
  if ((type !== 'movie' && type !== 'tv') || !Number.isInteger(id) || id <= 0) return null
  return {
    id,
    media_type: type,
    title: params.get('title') || 'Selected title',
    year: Number(params.get('year')) || null,
  }
}

function syncUrl(selection, { replace = false } = {}) {
  const url = new URL(window.location.href)
  if (!selection) {
    url.search = ''
  } else {
    url.searchParams.set('type', selection.media_type)
    url.searchParams.set('id', String(selection.id))
    url.searchParams.set('title', selection.title)
    if (selection.year) url.searchParams.set('year', String(selection.year))
    else url.searchParams.delete('year')
  }
  const method = replace ? 'replaceState' : 'pushState'
  window.history[method]({ franchiseRater: true }, '', url)
}


function ReelMark() {
  return (
    <svg className="brand__mark" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.6" />
      <circle cx="12" cy="12" r="2.1" fill="currentColor" />
      <circle cx="12" cy="6.7" r="1.5" fill="currentColor" />
      <circle cx="17.3" cy="12" r="1.5" fill="currentColor" />
      <circle cx="12" cy="17.3" r="1.5" fill="currentColor" />
      <circle cx="6.7" cy="12" r="1.5" fill="currentColor" />
    </svg>
  )
}

export default function App() {
  const [selection, setSelection] = useState(readSelectionFromUrl)
  const [compare, setCompare] = useState(null)

  useEffect(() => {
    function restoreFromHistory() {
      setSelection(readSelectionFromUrl())
      setCompare(null)
    }
    window.addEventListener('popstate', restoreFromHistory)
    return () => window.removeEventListener('popstate', restoreFromHistory)
  }, [])

  function openTitle(item) {
    setSelection(item)
    setCompare(null)
    syncUrl(item)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function goHome() {
    setSelection(null)
    setCompare(null)
    syncUrl(null)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="app">
      <header className="site-header">
        <button type="button" className="brand" onClick={goHome} aria-label="Franchise Rater home">
          <ReelMark />
          <span className="brand__text">
            Franchise <span className="brand__accent">Rater</span>
          </span>
        </button>
        <p className="site-header__hint">TMDB data, tallied</p>
      </header>

      <main>
        <section className={selection ? 'hero hero--compact' : 'hero'}>
          {!selection && (
            <>
              <div className="hero__intro">
                <h1>
                  The whole franchise,
                  <br />
                  by the numbers.
                </h1>
                <p className="hero__lede">
                  Search a film, show, or collection. We pull every entry from TMDB and total
                  the ratings, hours, and trend.
                </p>
                <SearchBar onSelect={openTitle} autoFocus />
              </div>

              <aside className="now-showing" aria-labelledby="now-showing-title">
                <div className="now-showing__head">
                  <h2 id="now-showing-title">Now showing</h2>
                  <span className="now-showing__hint">5 starters</span>
                </div>
                <ol className="strip">
                  {POPULAR_PICKS.map((pick, index) => (
                    <li key={`${pick.media_type}-${pick.id}`}>
                      <button
                        type="button"
                        className="strip__frame"
                        onClick={() => openTitle(pick)}
                      >
                        <span className="strip__no">{String(index + 1).padStart(2, '0')}</span>
                        <span className="strip__body">
                          <span className="strip__title">{pick.title}</span>
                          <span className="strip__meta">
                            {pick.year}, {pick.media_type === 'tv' ? 'TV series' : 'film'}
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ol>
              </aside>
            </>
          )}

          {selection && <SearchBar onSelect={openTitle} />}
        </section>

        {selection ? (
          <ResultsView
            key={`${selection.media_type}-${selection.id}`}
            selection={selection}
            compare={compare}
            onCompare={setCompare}
            onClearCompare={() => setCompare(null)}
            onBack={goHome}
          />
        ) : (
          <section className="ledger" aria-labelledby="ledger-title">
            <div className="ledger__intro">
              <h2 id="ledger-title">What the ledger shows</h2>
              <p>Every figure is computed from the entries TMDB returns. Nothing is estimated.</p>
            </div>
            <dl className="ledger__list">
              <div className="ledger__row">
                <dt>
                  <span className="ledger__no">01</span>Weighted rating
                </dt>
                <dd>Averaged by vote count, so one loud fanbase cannot carry a weak entry.</dd>
              </div>
              <div className="ledger__row">
                <dt>
                  <span className="ledger__no">02</span>Runtime
                </dt>
                <dd>
                  Total hours across every film or season, plus a rating-per-hour figure for the
                  whole run.
                </dd>
              </div>
              <div className="ledger__row">
                <dt>
                  <span className="ledger__no">03</span>Trend
                </dt>
                <dd>
                  A straight-line fit across ratings in release order, with the best and weakest
                  entries marked in the running order.
                </dd>
              </div>
            </dl>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <p>
          Ratings and artwork from TMDB. Stats and charts are computed from the data.
          Letterboxd links are plain outbound links.
        </p>
        <p>Franchise Rater, {new Date().getFullYear()}</p>
      </footer>
    </div>
  )
}
