export function Card({ title, note, actions, children, padded = true, className = '' }) {
  return (
    <section className={`card min-w-0 ${className}`}>
      {title && (
        <header className="flex min-h-12 flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2">
          <div className="min-w-0">
            <h2 className="font-semibold">{title}</h2>
            {note && <p className="text-[12px] text-muted">{note}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={padded ? 'p-4' : ''}>{children}</div>
    </section>
  )
}

export function MetricCard({ label, value, note, icon: Icon }) {
  return (
    <div className="card flex min-w-0 items-start justify-between gap-2 px-4 py-3">
      <div className="min-w-0">
        <p className="label">{label}</p>
        <p className="mt-1 text-[21px] leading-7 font-semibold">{value}</p>
        {note && <p className="text-[12px] text-muted">{note}</p>}
      </div>
      {Icon && <span className="rounded-md bg-pale-blue p-1.5 text-primary"><Icon size={16} aria-hidden /></span>}
    </div>
  )
}

/** Label and value pairs. */
export function Facts({ items, columns = 1 }) {
  return (
    <dl className={`grid gap-x-6 ${columns === 2 ? 'sm:grid-cols-2' : ''}`}>
      {items.filter(Boolean).map(([label, value]) => (
        <div key={label} className="flex items-baseline justify-between gap-4 border-b border-line py-1.5 last:border-0">
          <dt className="text-muted">{label}</dt>
          <dd className="num text-right text-[13px] break-words">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Used against a limit. The text carries the numbers, so the bar is decorative. */
export function Meter({ label, value, max, text }) {
  const share = max > 0 ? Math.min(1, value / max) : 0
  return (
    <div>
      <div className="mb-1 flex justify-between gap-2"><span>{label}</span><span className="num text-[13px]">{text}</span></div>
      <div className="h-2 overflow-hidden rounded-sm bg-pale-blue" aria-hidden>
        <div className={`h-full rounded-sm ${value > max ? 'bg-amber' : 'bg-primary'}`} style={{ width: `${100 * share}%` }} />
      </div>
    </div>
  )
}
