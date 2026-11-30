import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const GOLD = '#e3b34a'

function TrendTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const entry = payload[0].payload
  return (
    <div className="chart-tip">
      <strong>{entry.title}</strong>
      <span>
        {entry.year ?? '—'} · rating {entry.rating.toFixed(1)} / 10
      </span>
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
            <LineChart data={data} margin={{ top: 12, right: 18, bottom: 12, left: 0 }}>
              <CartesianGrid stroke="#262a33" strokeDasharray="3 3" />
              <XAxis
                dataKey="order"
                tickFormatter={(value) => data[value - 1]?.year ?? `#${value}`}
                tick={{ fill: '#8d919d', fontSize: 12 }}
                stroke="#333844"
                minTickGap={18}
                interval="preserveStartEnd"
              />
              <YAxis
                domain={[0, 10]}
                ticks={[0, 2, 4, 6, 8, 10]}
                tick={{ fill: '#8d919d', fontSize: 12 }}
                stroke="#333844"
                width={34}
              />
              <ReferenceLine y={7} stroke="#4fbf87" strokeDasharray="4 4" strokeOpacity={0.35} />
              <Tooltip content={<TrendTooltip />} cursor={{ stroke: '#3a3f4b' }} />
              <Line
                type="monotone"
                dataKey="rating"
                stroke={GOLD}
                strokeWidth={2.5}
                dot={{ r: 4, fill: GOLD, strokeWidth: 0 }}
                activeDot={{ r: 6, fill: '#fff2cf', stroke: GOLD, strokeWidth: 2 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
