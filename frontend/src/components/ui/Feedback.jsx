import { Inbox, TriangleAlert } from 'lucide-react'
import { Button } from './Button'

export function Skeleton({ rows = 4, className = '' }) {
  return (
    <div role="status" aria-label="Loading" className={`flex flex-col gap-2.5 ${className}`}>
      {Array.from({ length: rows }, (_, n) => (
        <div key={n} className="h-5 animate-pulse rounded-sm bg-line" style={{ width: `${100 - (n % 3) * 14}%` }} />
      ))}
    </div>
  )
}

export function EmptyState({ title, children, action, icon: Icon = Inbox }) {
  return (
    <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
      <Icon size={26} className="text-muted" aria-hidden />
      <p className="font-medium">{title}</p>
      {children && <p className="max-w-md text-muted">{children}</p>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return (
    <div role="alert">
      <EmptyState icon={TriangleAlert} title="This could not be loaded" action={onRetry && <Button size="sm" onClick={onRetry}>Try again</Button>}>
        {error.message}
      </EmptyState>
    </div>
  )
}

/** Chooses between loading, error, empty and content for one request. */
export function Loadable({ request, empty, isEmpty = (d) => Array.isArray(d) && d.length === 0, rows, children }) {
  if (request.loading) return <Skeleton rows={rows} className="p-4" />
  if (!request.data) return request.error ? <ErrorState error={request.error} onRetry={request.reload} /> : (empty ?? null)
  if (empty && isEmpty(request.data)) return empty
  return children(request.data)
}

export function Notice({ tone = 'info', title, children }) {
  const warning = tone === 'warning'
  return (
    <div className={`flex gap-2.5 rounded-md border px-3 py-2.5 ${warning ? 'border-amber bg-amber/10' : 'border-transparent bg-pale-blue'}`}>
      {warning && <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber" aria-hidden />}
      <div className="min-w-0">{title && <p className="font-medium">{title}</p>}{children && <div className="text-[13px]">{children}</div>}</div>
    </div>
  )
}
