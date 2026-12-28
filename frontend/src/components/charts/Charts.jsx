import {
  Bar, BarChart, CartesianGrid, Cell, LabelList, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

const AXIS = { fontSize: 12, fill: 'var(--color-muted)' }
const GRID = 'var(--color-line)'

function ChartTooltip({ active, payload, label, format, heading }) {
  if (!active || !payload?.length) return null
  return (
    <div className="card px-2.5 py-2 text-[12px] shadow-sm">
      <p className="font-medium">{heading ? heading(label, payload[0].payload) : label}</p>
      {payload.map((item) => (
        <p key={item.dataKey} className="mt-0.5 flex items-center gap-1.5">
          <span className="size-2 rounded-sm" style={{ background: item.payload.color ?? item.color }} aria-hidden />
          {item.name}: <span className="num">{format(item.value)}</span>
        </p>
      ))}
    </div>
  )
}

/** One bar per row with its value written beside it. rows: { label, value, color? }. */
export function BarList({ rows, format, name, labelWidth = 142 }) {
  return (
    <figure aria-label={`${name}: ${rows.map((r) => `${r.label} ${format(r.value)}`).join(', ')}`}>
      <ResponsiveContainer width="100%" height={rows.length * 34 + 8} initialDimension={{ width: 500, height: 200 }}>
        <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 84, top: 4, bottom: 4 }} accessibilityLayer>
          <XAxis type="number" hide domain={[0, 'dataMax']} />
          <YAxis type="category" dataKey="label" width={labelWidth} tick={{ ...AXIS, fill: 'var(--color-ink)' }} axisLine={{ stroke: GRID }} tickLine={false} />
          <Tooltip cursor={{ fill: 'var(--color-workspace)' }} content={<ChartTooltip format={format} />} />
          <Bar dataKey="value" name={name} barSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false} fill="var(--color-primary)">
            {rows.map((r) => <Cell key={r.label} fill={r.color ?? 'var(--color-primary)'} />)}
            <LabelList dataKey="value" position="right" formatter={format} style={{ fontSize: 12, fill: 'var(--color-ink)', fontFamily: 'var(--font-mono)' }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </figure>
  )
}

/** lines: { key, name, color, step? }. All lines share one axis and unit. */
export function LineSeries({ data, x, xLabel, lines, format, formatX = String, label, height = 230 }) {
  return (
    <figure aria-label={label}>
      {lines.length > 1 && (
        <ul className="mb-2 flex flex-wrap gap-4 text-[12px]">
          {lines.map((l) => <li key={l.key} className="flex items-center gap-1.5"><span className="h-0.5 w-4" style={{ background: l.color }} aria-hidden />{l.name}</li>)}
        </ul>
      )}
      <ResponsiveContainer width="100%" height={height} initialDimension={{ width: 500, height }}>
        <LineChart data={data} margin={{ left: 4, right: 12, top: 6, bottom: 18 }} accessibilityLayer>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey={x} type="number" domain={['dataMin', 'dataMax']} tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} tickFormatter={formatX}
            label={{ value: xLabel, position: 'insideBottom', offset: -10, fontSize: 12, fill: 'var(--color-muted)' }} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={72} domain={['auto', 'auto']} tickFormatter={format} />
          <Tooltip content={<ChartTooltip format={format} heading={(v) => `${xLabel}: ${formatX(v)}`} />} />
          {lines.map((l) => (
            <Line key={l.key} dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={2} type={l.step ? 'stepAfter' : 'linear'}
              dot={data.length < 2 ? { r: 4 } : false} activeDot={{ r: 5 }} isAnimationActive={false} connectNulls />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </figure>
  )
}

/** Measured bitstrings by shots. Feasible ones are green, and the table beside it repeats this in words. */
export function SampleChart({ samples }) {
  const rows = samples.map((s) => ({ ...s, color: s.feasible ? 'var(--color-success)' : 'var(--color-muted)' }))
  return (
    <figure aria-label="Most frequent measured bitstrings">
      <ul className="mb-2 flex gap-4 text-[12px]">
        <li className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-success" aria-hidden />Feasible</li>
        <li className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-muted" aria-hidden />Breaks a constraint</li>
      </ul>
      <ResponsiveContainer width="100%" height={210} initialDimension={{ width: 500, height: 210 }}>
        <BarChart data={rows} margin={{ left: 0, right: 8, top: 4, bottom: 18 }} accessibilityLayer>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="bits" tick={false} tickLine={false} axisLine={{ stroke: GRID }} label={{ value: 'Bitstring, most frequent first', position: 'insideBottom', offset: -6, fontSize: 12, fill: 'var(--color-muted)' }} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
          <ReferenceLine y={0} stroke={GRID} />
          <Tooltip cursor={{ fill: 'var(--color-workspace)' }} content={<ChartTooltip format={String} />} />
          <Bar dataKey="shots" name="Shots" maxBarSize={22} radius={[4, 4, 0, 0]} isAnimationActive={false}>
            {rows.map((r) => <Cell key={r.bits} fill={r.color} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </figure>
  )
}
