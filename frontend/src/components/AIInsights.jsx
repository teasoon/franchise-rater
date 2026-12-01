import { useEffect, useState } from 'react'
import { getAIAnalysis, captureFranchise, trainAIModel } from '../api.js'

function Metric({ label, value, suffix = '' }) {
  return <div className="ai-metric"><span>{label}</span><strong>{value == null ? '—' : `${value}${suffix}`}</strong></div>
}

export default function AIInsights({ franchise }) {
  const [analysis, setAnalysis] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState('')
  const [adminToken, setAdminToken] = useState('')

  async function refresh(signal) {
    setError('')
    try { setAnalysis(await getAIAnalysis(franchise.media_type, franchise.id, signal)) }
    catch (err) { if (err.name !== 'AbortError') setError(`Insights unavailable: ${err.message}`) }
  }

  useEffect(() => {
    const controller = new AbortController()
    setAnalysis(null)
    refresh(controller.signal)
    return () => controller.abort()
  }, [franchise.media_type, franchise.id])

  async function run(action) {
    setBusy(action); setNotice(''); setError('')
    try {
      if (action === 'capture') {
        const result = await captureFranchise(franchise.media_type, franchise.id, adminToken)
        setNotice(`Saved ${result.title} to the local training dataset (${result.entries} entries).`)
      } else {
        const result = await trainAIModel(adminToken)
        setNotice(result.trained ? `${result.model} trained on ${result.training_rows} rolling-origin examples. Validation MAE: ${result.metrics.mae}.` : result.message)
      }
      await refresh()
    } catch (err) { setError(err.message) }
    finally { setBusy('') }
  }

  return (
    <section className="panel ai-panel" aria-labelledby="ai-title">
      <div className="panel__head">
        <div><p className="panel__label">Predictive & diagnostic engine</p><h2 id="ai-title">What might come next?</h2></div>
        <span className="ai-status">{analysis?.model?.trained ? 'MODEL TRAINED' : 'BASELINE MODE'}</span>
      </div>
      {error && <p className="inline-error">{error}</p>}
      {!analysis && error && <p className="muted">The rest of the page still works — only the predictive panel failed to load.</p>}
      {analysis ? <>
        <div className="ai-metrics">
          <Metric label="Predicted next rating" value={analysis.prediction?.predicted_rating} suffix=" / 10" />
          <Metric label="Observed average" value={analysis.descriptive.average_rating} suffix=" / 10" />
          <Metric label="Rating volatility" value={analysis.descriptive.rating_volatility} />
          <Metric label="Trend / entry" value={analysis.descriptive.trend_per_entry} />
        </div>
        <div className="ai-explanation">
          <div><span className="ai-kicker">Forecast method</span><strong>{analysis.prediction?.method || 'Insufficient rated entries'}</strong>
            {analysis.prediction && <><p>Exploratory range: {analysis.prediction.lower_bound}–{analysis.prediction.upper_bound} / 10</p><p>{analysis.prediction.confidence_note}</p></>}
          </div>
          <div><span className="ai-kicker">Franchise profile</span><strong>{analysis.cluster || 'Not enough data'}</strong><p>{analysis.anomalies.length} statistical rating outlier(s) detected</p></div>
        </div>
        {analysis.anomalies.length > 0 && <div className="ai-anomalies"><span className="ai-kicker">Potential outliers</span>{analysis.anomalies.map(item => <div key={item.id}><strong>{item.title}</strong><span>{item.rating}/10 · {item.deviation > 0 ? '+' : ''}{item.deviation} vs franchise mean</span></div>)}</div>}
        {analysis.model?.feature_importance?.length > 0 && <div className="ai-importance"><span className="ai-kicker">Most influential features (permutation importance)</span>{analysis.model.feature_importance.slice(0, 4).map(item => <div key={item.feature}><span>{item.feature.replaceAll('_', ' ')}</span><strong>{item.importance}</strong></div>)}</div>}
      <p className="ai-method">{analysis.methodology}</p>
      {analysis.notes?.length > 0 && (
        <div className="ai-anomalies">
          <span className="ai-kicker">Notes</span>
          {analysis.notes.map((note) => (
            <div key={note}><span>{note}</span></div>
          ))}
        </div>
      )}
      </> : !error && <p className="muted">Loading analytical results…</p>}
      <div className="ai-admin">
        <label htmlFor="ai-admin-token">Admin token <span>(only needed if configured by the server)</span></label>
        <input id="ai-admin-token" type="password" autoComplete="off" value={adminToken} onChange={(event) => setAdminToken(event.target.value)} placeholder="Optional local / deployment token" />
      </div>
      <div className="ai-actions">
        <button className="button button--ghost" disabled={Boolean(busy)} onClick={() => run('capture')}>{busy === 'capture' ? 'Saving…' : 'Add franchise to training data'}</button>
        <button className="button" disabled={Boolean(busy)} onClick={() => run('train')}>{busy === 'train' ? 'Training…' : 'Train / refresh model'}</button>
      </div>
      {notice && <p className="ai-notice" role="status">{notice}</p>}
      {analysis?.model?.metrics && <p className="ai-model-meta">{analysis.model.model} · {analysis.model.training_rows} examples · validation MAE {analysis.model.metrics.mae} · RMSE {analysis.model.metrics.rmse}</p>}
    </section>
  )
}
