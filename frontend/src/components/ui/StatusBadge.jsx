import { Ban, CircleCheck, CircleDashed, CircleDot, LoaderCircle, TriangleAlert } from 'lucide-react'
import { title } from '../../utils/format'

const GOOD = ['bg-pale-green text-success', CircleCheck]
const INFO = ['bg-pale-blue text-primary', CircleDot]
const WARN = ['bg-amber/15 text-ink', TriangleAlert]
const PLAIN = ['bg-workspace text-muted', CircleDashed]

const STATES = {
  completed: GOOD, valid: GOOD, active: GOOD, optimal: GOOD, feasible: GOOD,
  running: ['bg-pale-blue text-primary', LoaderCircle], scheduled: INFO, planning: INFO, full: INFO, hybrid: INFO,
  infeasible: WARN, failed: WARN, invalid: WARN, warning: WARN, subproblem: WARN,
  queued: PLAIN, draft: PLAIN, pending: PLAIN, archived: PLAIN, cancelled: ['bg-workspace text-muted', Ban],
}

export function StatusBadge({ status, label }) {
  const [style, Icon] = STATES[status] ?? PLAIN
  return (
    <span className={`inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-[12px] font-medium whitespace-nowrap ${style}`}>
      <Icon size={12} aria-hidden className={status === 'running' ? 'animate-spin' : ''} />{label ?? title(status)}
    </span>
  )
}

export function InfoBadge({ children }) {
  return <span className="inline-flex items-center gap-1 rounded-sm bg-pale-blue px-1.5 py-0.5 text-[12px] font-medium whitespace-nowrap text-primary">{children}</span>
}
