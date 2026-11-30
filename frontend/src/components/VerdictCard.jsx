import { formatScore, scoreBand } from '../format.js'

export default function VerdictCard({ verdict, status, error, onRetry, disabled = false }) {
  if (disabled) {
    return (
      <section className="panel verdict verdict--disabled">
        <p className="eyebrow">Claude’s verdict</p>
        <h2 className="verdict__phrase">Verdicts disabled</h2>
        <p className="muted">
          This server has no Anthropic API key configured, so AI verdicts are turned
          off. Stats, charts, and the runtime × rating plot still work. To enable
          verdicts, set <code>ANTHROPIC_API_KEY</code> in <code>backend/.env</code> and
          restart the API.
        </p>
      </section>
    )
  }
  if (status === 'loading') {
    return (
      <section className="panel verdict verdict--loading" aria-busy="true">
        <p className="eyebrow">Claude’s verdict</p>
        <div className="skeleton skeleton--score" />
        <div className="skeleton skeleton--line" />
        <div className="skeleton skeleton--line" />
        <div className="skeleton skeleton--line skeleton--short" />
        <p className="muted verdict__wait">Reading the data and weighing the runtime…</p>
      </section>
    )
  }

  if (status === 'error') {
    return (
      <section className="panel verdict verdict--error">
        <p className="eyebrow">Claude’s verdict</p>
        <h2 className="verdict__phrase">No verdict this time</h2>
        <p className="muted">{error}</p>
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      </section>
    )
  }

  if (!verdict) return null
  const data = verdict.verdict

  return (
    <section className={`panel verdict verdict--${scoreBand(data.score)}`}>
      <div className="verdict__top">
        <p className="eyebrow">Claude’s verdict</p>
        {verdict.cached && <span className="tag">cached</span>}
      </div>

      <div className="verdict__score-row">
        <p className="verdict__score" aria-label={`${data.score} out of 5`}>
          <span>{formatScore(data.score)}</span>
          <small>/5</small>
        </p>
        <div className="verdict__headline">
          <h2 className="verdict__phrase">{data.verdict}</h2>
          <span className={`confidence confidence--${data.confidence}`}>
            {data.confidence} confidence
          </span>
        </div>
      </div>

      <p className="verdict__reasoning">{data.reasoning}</p>

      <div className="verdict__lists">
        <div>
          <h3>Best entries</h3>
          {data.best_entries.length ? (
            <ul>
              {data.best_entries.map((title) => (
                <li key={title}>{title}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">Nothing stands out.</p>
          )}
        </div>
        <div>
          <h3>Skip</h3>
          {data.skip.length ? (
            <ul className="verdict__skip">
              {data.skip.map((title) => (
                <li key={title}>{title}</li>
              ))}
            </ul>
          ) : (
            <p className="muted">Nothing to skip.</p>
          )}
        </div>
      </div>

      <p className="verdict__foot">
        {verdict.model} · {new Date(verdict.generated_at).toLocaleDateString()}
      </p>
    </section>
  )
}
