import {
  CartesianGrid,
  Legend,
  ReferenceArea,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts'
import { formatRuntime } from '../format.js'
import { CHART } from '../theme.js'

const LONG_MINUTES = 120
const ANIMATE = import.meta.env.MODE !== 'test'

function points(entries) {
  return (entries || []).filter((entry) => entry.runtime > 0 && entry.rating != null)
}

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const entry = payload[0].payload
  return (
    <div className="chart-tip">
      <strong>{entry.title}</strong>
      <span>
        {entry.year ?? '—'} · {formatRuntime(entry.runtime)}
        {entry.episode_count ? ` · ${entry.episode_count} eps` : ''}
      </span>
      <span>Rating {entry.rating.toFixed(1)} / 10</span>
      {entry.vote_count ? <span>{entry.vote_count.toLocaleString()} votes</span> : null}
    </div>
  )
}

function Dot({ cx, cy, fill }) {
  if (cx == null || cy == null) return null
  return (
    <g className="scatter-dot">
      <circle
        cx={cx}
        cy={cy}
        r={5.5}
        fill={fill}
        stroke={CHART.ground}
        strokeWidth={1.5}
      />
    </g>
  )
}

export default function RuntimeScatter({ primary, compare }) {
  const primaryPoints = points(primary?.entries)
  const comparePoints = points(compare?.entries)
  const all = [...primaryPoints, ...comparePoints]

  if (primaryPoints.length === 0) {
    return (
      <section className="panel chart-panel">
        <div className="panel__head">
          <div>
            <p className="panel__label">Runtime × rating</p>
            <h2>Cost vs. quality</h2>
          </div>
        </div>
        <p className="chart-empty">
          TMDB has no runtime data for these entries, so there is nothing to plot.
        </p>
      </section>
    )
  }

  const maxRuntime = Math.max(180, ...all.map((entry) => entry.runtime))
  const xMax = Math.ceil(maxRuntime / 30) * 30

  return (
    <section className="panel chart-panel">
      <div className="panel__head">
        <div>
          <p className="panel__label">Runtime × rating</p>
          <h2>Cost vs. quality</h2>
        </div>
        <p className="chart-panel__hint">
          Upper band: 2h+ and 7.0+. Lower band: 2h+ and under 6.0.
        </p>
      </div>

      <div className="chart-wrap">
        <ResponsiveContainer width="100%" height={330}>
          <ScatterChart margin={{ top: 26, right: 18, bottom: 42, left: 0 }}>
            <CartesianGrid stroke={CHART.grid} strokeDasharray="2 4" />
            <XAxis
              type="number"
              dataKey="runtime"
              name="Runtime"
              domain={[0, xMax]}
              tick={{ fill: CHART.muted, fontSize: 12 }}
              stroke={CHART.axis}
              label={{
                value: 'Runtime (minutes)',
                position: 'insideBottom',
                offset: -26,
                fill: CHART.muted,
                fontSize: 12,
              }}
            />
            <YAxis
              type="number"
              dataKey="rating"
              name="Rating"
              domain={[0, 10]}
              ticks={[0, 2, 4, 6, 8, 10]}
              tick={{ fill: CHART.muted, fontSize: 12 }}
              stroke={CHART.axis}
              width={34}
            />
            <ZAxis range={[90, 90]} />
            <ReferenceArea
              x1={LONG_MINUTES}
              x2={xMax}
              y1={7}
              y2={10}
              fill={CHART.sage}
              fillOpacity={0.07}
              stroke="none"
              ifOverflow="hidden"
              label={{
                value: 'worth it',
                position: 'insideTopRight',
                fill: CHART.sage,
                fontSize: 11,
              }}
            />
            <ReferenceArea
              x1={LONG_MINUTES}
              x2={xMax}
              y1={0}
              y2={6}
              fill={CHART.vermilion}
              fillOpacity={0.07}
              stroke="none"
              ifOverflow="hidden"
              label={{
                value: 'long and low-rated',
                position: 'insideBottomRight',
                fill: CHART.vermilion,
                fontSize: 11,
              }}
            />
            <Tooltip
              content={<ChartTooltip />}
              cursor={{ strokeDasharray: '4 4', stroke: 'rgba(236, 174, 74, 0.45)' }}
            />
            <Legend
              verticalAlign="top"
              align="right"
              height={28}
              iconType="circle"
              wrapperStyle={{ fontSize: 12, color: CHART.muted }}
            />
            <Scatter
              name={primary.title}
              data={primaryPoints}
              fill={CHART.amber}
              shape={<Dot />}
              animationDuration={800}
              isAnimationActive={ANIMATE}
            />
            {comparePoints.length > 0 && (
              <Scatter
                name={compare.title}
                data={comparePoints}
                fill={CHART.steel}
                shape={<Dot />}
                animationDuration={800}
                animationBegin={120}
                isAnimationActive={ANIMATE}
              />
            )}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="chart-note">Hover a dot for the title, year, runtime, and rating.</p>
    </section>
  )
}
