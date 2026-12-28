const empty = '–'
const isEmpty = (v) => v === null || v === undefined || Number.isNaN(v)

export const integer = (v) => (isEmpty(v) ? empty : Math.round(v).toLocaleString('en-IN'))
export const decimal = (v, digits = 2) =>
  isEmpty(v) ? empty : v.toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const rupees = (v) => (isEmpty(v) ? empty : `₹${integer(v)}`)
export const percent = (v, digits = 1) => (isEmpty(v) ? empty : `${(100 * v).toFixed(digits)}%`)
export const signedPercent = (v) => (isEmpty(v) ? empty : `${v > 0 ? '+' : ''}${(100 * v).toFixed(2)}%`)
export const km = (v) => (isEmpty(v) ? empty : `${decimal(v)} km`)
export const seconds = (v) => (isEmpty(v) ? empty : v < 60 ? `${v.toFixed(v < 10 ? 2 : 1)} s` : `${(v / 60).toFixed(1)} min`)
export const bytes = (v) => (v < 1024 ? `${v} B` : v < 1048576 ? `${(v / 1024).toFixed(1)} KB` : `${(v / 1048576).toFixed(1)} MB`)
export const dateTime = (v) =>
  v ? new Date(v).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : empty
export const date = (v) =>
  v ? new Date(v).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : empty
export const title = (v) => (v ? v.charAt(0).toUpperCase() + v.slice(1).replaceAll('_', ' ') : empty)

export const SOLVERS = {
  classical: { label: 'Classical (CP-SAT)', color: 'var(--color-classical)' },
  quantum: { label: 'Quantum (QAOA, simulated)', color: 'var(--color-quantum)' },
  hybrid: { label: 'Hybrid (QAOA + classical)', color: 'var(--color-hybrid)' },
}
export const RESOURCES = { staff: 'Polling staff', evm: 'EVM sets', security: 'Security personnel' }
export const COSTS = [
  ['distance_cost', 'Voter travel'],
  ['station_cost', 'Station operation'],
  ['staff_cost', 'Staff'],
  ['evm_cost', 'EVM sets'],
  ['security_cost', 'Security'],
  ['imbalance_cost', 'Load imbalance'],
]
export const isActive = (run) => run.status === 'queued' || run.status === 'running'
/** The lowest-cost plan for a whole district, or any feasible run when there is none. */
export const cheapestPlan = (runs) =>
  runs.filter((r) => r.scope === 'full').sort((a, b) => a.objective_total - b.objective_total)[0] ?? runs[0]
