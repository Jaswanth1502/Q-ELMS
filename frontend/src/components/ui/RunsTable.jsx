import { Ban, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useAction } from '../../hooks/useAction'
import { api } from '../../services/api'
import { useAuth } from '../../state/auth'
import { dateTime, isActive, rupees, seconds, SOLVERS } from '../../utils/format'
import { IconButton } from './Button'
import { DataTable } from './DataTable'
import { ConfirmModal } from './Dialog'
import { RunProgress } from './RunProgress'
import { StatusBadge } from './StatusBadge'

export function RunsTable({ runs, onChange, pageSize = 8 }) {
  const { canEdit } = useAuth()
  const { act, busy } = useAction()
  const [erasing, setErasing] = useState(null)
  const run = async (request, message) => (await act(request, message)).ok && onChange()
  const columns = [
    { key: 'id', header: 'Run', numeric: true },
    { key: 'solver_type', header: 'Solver', render: (r) => <><p>{SOLVERS[r.solver_type].label}</p><p className="text-muted">{r.configuration_name}, dataset v{r.dataset_version}</p></> },
    { key: 'status', header: 'Status', render: (r) => (isActive(r) ? <RunProgress run={r} /> : <StatusBadge status={r.status} />) },
    { key: 'message', header: 'Outcome', sortable: false, render: (r) => <span className="line-clamp-2 max-w-md" title={r.message}>{r.message || '–'}</span> },
    { key: 'objective_total', header: 'Cost', numeric: true, render: (r) => rupees(r.objective_total) },
    { key: 'solve_seconds', header: 'Solve time', numeric: true, render: (r) => seconds(r.solve_seconds) },
    { key: 'created_at', header: 'Started', render: (r) => <span className="whitespace-nowrap">{dateTime(r.created_at)}</span> },
  ]
  if (canEdit) {
    columns.push({
      key: 'action', header: <span className="sr-only">Actions</span>, sortable: false,
      render: (r) => (
        <span role="presentation" onClick={(e) => e.stopPropagation()}>
          {isActive(r)
            ? <IconButton icon={Ban} label={`Cancel run ${r.id}`} disabled={busy || r.cancel_requested} onClick={() => run(() => api.cancelRun(r.id), 'Cancellation requested')} />
            : <IconButton icon={Trash2} label={`Delete run ${r.id}`} disabled={busy} onClick={() => setErasing(r)} />}
        </span>
      ),
    })
  }
  const erase = async () => {
    await run(() => api.deleteRun(erasing.id), 'Run deleted')
    setErasing(null)
  }
  return (
    <>
      <DataTable caption="Runs" rows={runs} columns={columns} pageSize={pageSize} />
      {erasing && (
        <ConfirmModal title="Delete run" confirmLabel="Delete run" busy={busy} onConfirm={erase} onClose={() => setErasing(null)}>
          Run {erasing.id}, its results and its experiments will be deleted. It cannot be undone.
        </ConfirmModal>
      )}
    </>
  )
}
