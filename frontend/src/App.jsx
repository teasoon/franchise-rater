import { useEffect, useRef, useState } from 'react'
import ResultsView from './components/ResultsView.jsx'
import SearchBar from './components/SearchBar.jsx'

const EYEBROWS = [
  'Before you commit the weekend',
  'Six films. One weekend. Worth it?',
  'Because the sequel is always a gamble',
]

const POPULAR_PICKS = [
  { id: 438631, media_type: 'movie', title: 'Dune', year: 2021, emoji: '🏜️' },
  { id: 238, media_type: 'movie', title: 'The Godfather', year: 1972, emoji: '🍝' },
  {
    id: 120,
    media_type: 'movie',
    title: 'The Lord of the Rings: The Fellowship of the Ring',
    year: 2001,
    emoji: '💍',
  },
  { id: 1396, media_type: 'tv', title: 'Breaking Bad', year: 2008, emoji: '🧪' },
  { id: 671, media_type: 'movie', title: "Harry Potter and the Sorcerer's Stone", year: 2001, emoji: '🪄' },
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
  const [eyebrowIndex, setEyebrowIndex] = useState(0)
  const heroRef = useRef(null)

  useEffect(() => {
    if (selection) return undefined
    const reduced =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced) return undefined
    const timer = window.setInterval(
      () => setEyebrowIndex((index) => (index + 1) % EYEBROWS.length),
      4200,
    )
    return () => window.clearInterval(timer)
  }, [selection])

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

  function trackSpotlight(event) {
    const node = heroRef.current
    if (!node) return
    const rect = node.getBoundingClientRect()
    node.style.setProperty('--mx', `${event.clientX - rect.left}px`)
    node.style.setProperty('--my', `${event.clientY - rect.top}px`)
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
        <p className="site-header__hint">TMDB data · franchise stats</p>
      </header>

      <main>
        <section
          ref={heroRef}
          className={selection ? 'hero hero--compact' : 'hero'}
          onPointerMove={trackSpotlight}
        >
          {!selection && (
            <div className="hero__intro">
              <p className="eyebrow eyebrow--rotator" key={eyebrowIndex}>
                {EYEBROWS[eyebrowIndex]}
              </p>
              <h1>
                Is the whole franchise <em>worth it?</em>
              </h1>
              <p className="hero__lede">
                Search a film, show, or franchise. We pull ratings, runtimes, and release
                years from TMDB, and compute the stats that matter.
              </p>
              <div className="hero__picks" aria-label="Popular picks">
                <span className="hero__picks-label">Try one</span>
                {POPULAR_PICKS.map((pick) => (
                  <button
                    type="button"
                    key={`${pick.media_type}-${pick.id}`}
                    className="pick"
                    onClick={() => openTitle(pick)}
                  >
                    <span aria-hidden="true">{pick.emoji}</span>
                    {pick.title}
                  </button>
                ))}
              </div>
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
              <span className="how__emoji" aria-hidden="true">
                🔎
              </span>
              <h2>Search anything</h2>
              <p>Films, TV shows, and whole TMDB collections. No account needed.</p>
            </div>
            <div className="how__card">
              <span className="how__number">02</span>
              <span className="how__emoji" aria-hidden="true">
                📊
              </span>
              <h2>Real numbers</h2>
              <p>
                Weighted ratings, total hours, and the runtime-versus-quality scatter —
                all computed from TMDB data.
              </p>
            </div>
            <div className="how__card">
              <span className="how__number">03</span>
              <span className="how__emoji" aria-hidden="true">
                ⚔️
              </span>
              <h2>Compare &amp; explore</h2>
              <p>
                Browse entries, compare two franchises, and see which ones earn their runtime.
              </p>
            </div>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <p>
          Ratings and artwork from TMDB. Stats and charts are computed from the data.
          Letterboxd links are plain outbound links.
        </p>
        <p className="muted">Franchise Rater · {new Date().getFullYear()}</p>
      </footer>
    </div>
  )
}
