import { Download } from 'lucide-react'
import { useState } from 'react'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card, Facts } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { SelectField } from '../components/ui/Field'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import { useScenario } from '../state/scenario'
import { bytes, cheapestPlan, dateTime, rupees, SOLVERS, title } from '../utils/format'

const ALLOCATION = [['pdf', 'PDF report'], ['xlsx', 'Excel workbook'], ['csv', 'Stations CSV'], ['geojson', 'GeoJSON map'], ['json', 'JSON data']]
const COMPARISON = ALLOCATION.filter(([format]) => format !== 'geojson').map(([format, label]) => [format, format === 'csv' ? 'Runs CSV' : label])

function Formats({ formats, onExport, busy }) {
  return <div className="flex flex-wrap gap-2">{formats.map(([format, label], n) => <Button key={format} icon={Download} variant={n ? 'secondary' : 'primary'} busy={busy} onClick={() => onExport(format)}>{label}</Button>)}</div>
}

export default function Reports() {
  const { scenario } = useScenario()
  const [runId, setRunId] = useState(null)
  const { act, busy } = useAction()
  const id = scenario?.dataset_id ? scenario.id : null
  const runs = useApi(id && ['finished', id], () => api.runs({ scenario_id: id, limit: 200 }))
  const history = useApi(id && ['reports', id], () => api.reports(id))
  if (!id) return <><PageHeader title="Reports and Exports" /><NeedsData scenario={scenario} /></>
  const finished = (runs.data?.items ?? []).filter((r) => r.is_feasible !== null)
  const plans = finished.filter((r) => r.is_feasible)
  const run = plans.find((r) => r.id === runId) ?? cheapestPlan(plans)
  const save = async (request) => (await act(request, (name) => `${name} downloaded`)).ok && history.reload()
  return (
    <>
      <PageHeader title="Reports and Exports" description="Files are generated from stored results at the moment you download them." />
      <Loadable request={runs} rows={6}>
        {() => (
          <div className="grid items-start gap-4 xl:grid-cols-2">
            <Card title="Station allocation" note="Stations, resources and zone assignments of one run">
              {!run ? <EmptyState title="No feasible plan to export">Run a solver first.</EmptyState> : (
                <div className="flex flex-col gap-4">
                  <SelectField label="Run" value={run.id} onChange={(v) => setRunId(Number(v))} options={plans.map((r) => [r.id, `Run ${r.id}, ${SOLVERS[r.solver_type].label}, ${rupees(r.objective_total)}`])} />
                  <Facts items={[['Configuration', run.configuration_name], ['Dataset version', run.dataset_version], ['Stations', run.stations_opened], ['Finished', dateTime(run.finished_at)], ['Instance', run.instance_checksum.slice(0, 16)]]} />
                  {run.scope === 'subproblem' && <Notice tone="warning">This run covers part of the district. The report says so and is not a district plan.</Notice>}
                  <Formats formats={ALLOCATION} busy={busy} onExport={(f) => save(() => api.exportAllocation(run.id, f))} />
                </div>
              )}
            </Card>
            <Card title="Solver comparison" note="All finished runs of this scenario, grouped by instance">
              {finished.length === 0 ? <EmptyState title="No finished runs">Run a solver first.</EmptyState> : (
                <div className="flex flex-col gap-4">
                  <Facts items={[['Finished runs', finished.length], ['Distinct instances', new Set(finished.map((r) => r.instance_checksum)).size]]} />
                  <Formats formats={COMPARISON} busy={busy} onExport={(f) => save(() => api.exportComparison(id, f))} />
                </div>
              )}
            </Card>
          </div>
        )}
      </Loadable>
      <Card title="Export history" note="The checksum identifies the exact file that was delivered" padded={false}>
        <Loadable request={history} empty={<EmptyState title="Nothing exported yet" />}>
          {(rows) => (
            <DataTable caption="Export history" rows={rows} columns={[
              { key: 'created_at', header: 'Time', render: (r) => <span className="whitespace-nowrap">{dateTime(r.created_at)}</span> },
              { key: 'report_type', header: 'Report', render: (r) => title(r.report_type) }, { key: 'filename', header: 'File', render: (r) => <span className="num">{r.filename}</span> },
              { key: 'size_bytes', header: 'Size', numeric: true, render: (r) => bytes(r.size_bytes) }, { key: 'created_by', header: 'By', render: (r) => r.created_by ?? '–' },
              { key: 'sha256', header: 'SHA-256', render: (r) => <span className="num" title={r.sha256}>{r.sha256.slice(0, 12)}</span> },
            ]} />
          )}
        </Loadable>
      </Card>
    </>
  )
}
