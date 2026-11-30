export function formatRuntime(minutes) {
  if (!minutes || minutes <= 0) return '—'
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  if (!hours) return `${mins}m`
  return mins ? `${hours}h ${mins}m` : `${hours}h`
}

export function formatNumber(value, digits = 2) {
  if (value == null || Number.isNaN(value)) return '—'
  return Number(value.toFixed(digits)).toLocaleString()
}

/** Bucket a 0–10 rating so the UI can colour it. */
export function ratingBand(rating) {
  if (rating == null) return 'none'
  if (rating >= 8) return 'great'
  if (rating >= 7) return 'good'
  if (rating >= 6) return 'meh'
  return 'bad'
}

/** A friendly, rule-based reaction to the stats. */
export function vibeFor(stats) {
  const rating = stats?.weighted_average_rating
  if (rating == null) return { emoji: '🎬', label: 'Waiting on ratings' }
  if (rating >= 8 && stats.trend === 'improving') {
    return { emoji: '🔥', label: 'Certified binge — and getting better' }
  }
  if (rating >= 8) return { emoji: '🏆', label: 'Elite franchise. Clear the calendar.' }
  if (rating >= 7 && (stats.total_runtime_hours ?? 0) >= 10) {
    return { emoji: '🍿', label: 'Worth the marathon' }
  }
  if (rating >= 7) return { emoji: '✨', label: 'Solid — hit the highlights' }
  if (rating >= 6) return { emoji: '🎲', label: 'Mixed bag. Pick your entries.' }
  return { emoji: '🧊', label: 'Proceed with caution' }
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
