import SearchBar from './SearchBar.jsx'

export default function CompareBar({ compare, onSelect, onClear }) {
  return (
    <section className="panel compare">
      <div>
        <p className="panel__label">Compare mode</p>
        <h2>Put a second franchise on the plot</h2>
        <p className="muted">Both sets of entries share the runtime × rating axes.</p>
      </div>
      <div className="compare__control">
        {compare ? (
          <div className="compare__chip" aria-live="polite">
            <span className="compare__tag" aria-hidden="true" />
            <span>{compare.title}</span>
            <button type="button" onClick={onClear} aria-label="Remove comparison">
              ×
            </button>
          </div>
        ) : (
          <SearchBar compact placeholder="Search a second title…" onSelect={onSelect} />
        )}
      </div>
    </section>
  )
}
