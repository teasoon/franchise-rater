import { useState } from 'react'
import ResultsView from './components/ResultsView.jsx'
import SearchBar from './components/SearchBar.jsx'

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

function syncUrl(selection) {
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
  window.history.replaceState({}, '', url)
}

export default function App() {
  const [selection, setSelection] = useState(readSelectionFromUrl)
  const [compare, setCompare] = useState(null)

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
          <span className="brand__mark" aria-hidden="true">
            ★
          </span>
          <span className="brand__text">
            Franchise <em>Rater</em>
          </span>
        </button>
        <p className="site-header__hint">TMDB data · Claude verdict</p>
      </header>

      <main>
        <section className={selection ? 'hero hero--compact' : 'hero'}>
          {!selection && (
            <div className="hero__intro">
              <p className="eyebrow">Before you commit the weekend</p>
              <h1>
                Is the whole franchise <em>worth it?</em>
              </h1>
              <p className="hero__lede">
                Search a film, show, or franchise. We pull ratings, runtimes, and release
                years from TMDB, then Claude gives you a straight answer out of 5.
              </p>
            </div>
          )}
          <SearchBar onSelect={openTitle} autoFocus={!selection} />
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
          <section className="how" aria-label="How it works">
            <div className="how__card">
              <span className="how__number">01</span>
              <h2>Search anything</h2>
              <p>Films, TV shows, and whole TMDB collections. No account needed.</p>
            </div>
            <div className="how__card">
              <span className="how__number">02</span>
              <h2>Real numbers</h2>
              <p>
                Weighted ratings, total hours, and the runtime-versus-quality scatter —
                all computed from TMDB data.
              </p>
            </div>
            <div className="how__card">
              <span className="how__number">03</span>
              <h2>A straight answer</h2>
              <p>
                Claude reads the numbers and returns a score, a verdict, and what to skip.
              </p>
            </div>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <p>
          Ratings and artwork from TMDB. Verdicts are generated opinions, not facts.
          Letterboxd links are plain outbound links.
        </p>
        <p className="muted">Franchise Rater · {new Date().getFullYear()}</p>
      </footer>
    </div>
  )
}
