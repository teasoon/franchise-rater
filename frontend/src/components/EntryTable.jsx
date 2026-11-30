import { formatRuntime } from '../format.js'

export default function EntryTable({ entries, stats }) {
  const bestId = stats.best_entry?.id
  const worstId = stats.worst_entry?.id

  return (
    <section className="panel table-panel">
      <div className="panel__head">
        <h2>Every entry</h2>
        <p className="muted">
          {entries.length} {entries.length === 1 ? 'entry' : 'entries'} in release order
        </p>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Title</th>
              <th scope="col">Year</th>
              <th scope="col">Rating</th>
              <th scope="col">Votes</th>
              <th scope="col">Runtime</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.id}>
                <td className="cell-title">
                  {entry.letterboxd_url ? (
                    <a href={entry.letterboxd_url} target="_blank" rel="noreferrer">
                      {entry.title}
                    </a>
                  ) : (
                    entry.title
                  )}
                  {entry.id === bestId && <span className="badge badge--best">best</span>}
                  {entry.id === worstId && entries.length > 1 && (
                    <span className="badge badge--worst">weakest</span>
                  )}
                </td>
                <td>{entry.year ?? '—'}</td>
                <td>
                  {entry.rating != null ? (
                    <span className="rating-cell">
                      <span
                        className="rating-bar"
                        style={{ '--rating': `${(entry.rating / 10) * 100}%` }}
                        aria-hidden="true"
                      />
                      {entry.rating.toFixed(1)}
                    </span>
                  ) : (
                    '—'
                  )}
                </td>
                <td>{entry.vote_count ? entry.vote_count.toLocaleString() : '—'}</td>
                <td>
                  {formatRuntime(entry.runtime)}
                  {entry.episode_count ? (
                    <span className="muted"> · {entry.episode_count} eps</span>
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
