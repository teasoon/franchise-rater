export function formatRuntime(minutes) {
  if (!minutes || minutes <= 0) return '—'
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  if (!hours) return `${mins}m`
  return mins ? `${hours}h ${mins}m` : `${hours}h`
}

export function formatScore(score) {
  if (score == null) return '—'
  return Number.isInteger(score) ? String(score) : score.toFixed(1)
}

export function formatNumber(value, digits = 2) {
  if (value == null || Number.isNaN(value)) return '—'
  return Number(value.toFixed(digits)).toLocaleString()
}

export function scoreBand(score) {
  if (score >= 4.5) return 'great'
  if (score >= 3.5) return 'good'
  if (score >= 2.5) return 'mixed'
  return 'bad'
}

export function trendLabel(trend) {
  if (trend === 'improving') return 'Improving ↗'
  if (trend === 'declining') return 'Declining ↘'
  return 'Flat →'
}

export function initials(title = '') {
  return title
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase()
}
