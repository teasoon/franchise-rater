import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const GOLD = '#f5c451'
const ANIMATE = import.meta.env.MODE !== 'test'

function TrendTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const entry = payload[0].payload
  return (
    <div className="chart-tip">
      <strong>{entry.title}</strong>
      <span>
        {entry.year ?? '—'} · rating {entry.rating.toFixed(1)} / 10
      </span>
      {entry.vote_count ? <span>{entry.vote_count.toLocaleString()} votes</span> : null}
    </div>
  )
}

export default function TrendLine({ entries }) {
  const data = (entries || [])
    .filter((entry) => entry.rating != null)
    .map((entry, index) => ({ ...entry, order: index + 1 }))

  return (
    <section className="panel chart-panel">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Rating over time</p>
          <h2>Is it getting better?</h2>
        </div>
        <p className="chart-panel__hint">Release order, oldest to newest.</p>
      </div>

      {data.length < 2 ? (
        <p className="chart-empty">
          Need at least two rated entries to draw a trend. This one stands alone.
        </p>
      ) : (
        <div className="chart-wrap">
          <ResponsiveContainer width="100%" height={250}>
            <AreaChart data={data} margin={{ top: 12, right: 18, bottom: 12, left: 0 }}>
              <defs>
                <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={GOLD} stopOpacity={0.38} />
                  <stop offset="100%" stopColor={GOLD} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#2a2e3b" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="order"
                tickFormatter={(value) => data[value - 1]?.year ?? `#${value}`}
                tick={{ fill: '#9aa0b4', fontSize: 12 }}
                stroke="#363b4a"
                minTickGap={18}
                interval="preserveStartEnd"
              />
              <YAxis
                domain={[0, 10]}
                ticks={[0, 2, 4, 6, 8, 10]}
                tick={{ fill: '#9aa0b4', fontSize: 12 }}
                stroke="#363b4a"
                width={34}
              />
              <ReferenceLine y={7} stroke="#4ade80" strokeDasharray="4 4" strokeOpacity={0.35} />
              <Tooltip content={<TrendTooltip />} cursor={{ stroke: 'rgba(245, 196, 81, 0.45)' }} />
              <Area
                type="monotone"
                dataKey="rating"
                stroke={GOLD}
                strokeWidth={2.5}
                fill="url(#trendFill)"
                dot={{ r: 4, fill: GOLD, strokeWidth: 0 }}
                activeDot={{ r: 6, fill: '#fff2cf', stroke: GOLD, strokeWidth: 2 }}
                animationDuration={800}
                isAnimationActive={ANIMATE}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
