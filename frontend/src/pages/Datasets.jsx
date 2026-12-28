import { CircleCheck, Download, FileUp, Plus, Trash2, TriangleAlert } from 'lucide-react'
import { useRef, useState } from 'react'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Button, IconButton } from '../components/ui/Button'
import { Card, Facts, MetricCard } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmModal, FormModal } from '../components/ui/Dialog'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { NumberField, TextField } from '../components/ui/Field'
import { StatusBadge } from '../components/ui/StatusBadge'
import { Tabs } from '../components/ui/Tabs'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { useScenario } from '../state/scenario'
import { dateTime, decimal, integer, rupees, title } from '../utils/format'
import { number } from '../utils/validation'

const GENERATE = [
  ['zone_count', 'Demand zones', 40, { min: 2, max: 300, integer: true }],
  ['candidate_count', 'Candidate locations', 20, { min: 1, max: 100, integer: true }],
  ['mean_voters', 'Mean voters per zone', 900, { min: 50, max: 3000, integer: true }],
  ['urban_share', 'Urban share (0 to 1)', 0.55, { min: 0, max: 1 }],
  ['high_risk_share', 'High-risk site share (0 to 1)', 0.2, { min: 0, max: 1 }],
  ['seed', 'Random seed', 42, { min: 0, max: 2147483647, integer: true }],
]

function GenerateModal({ scenario, onClose, onDone }) {
  const { act, busy } = useAction()
  const form = useForm({ label: '', ...Object.fromEntries(GENERATE.map(([key, , value]) => [key, value])) },
    (v) => Object.fromEntries(GENERATE.map(([key, , , rule]) => [key, number(v[key], rule)])))
  const submit = form.submit(async (v) => {
    const body = { label: v.label, ...Object.fromEntries(GENERATE.map(([key]) => [key, Number(v[key])])) }
    const { ok, result } = await act(() => api.generateDataset(scenario.id, body), (d) => `Version ${d.version} created and activated`)
    if (ok) onDone(result)
  })
  return (
    <FormModal title="Generate synthetic data" submitLabel="Generate" busy={busy} onClose={onClose} onSubmit={submit}>
      <p className="text-muted">Points are placed inside {scenario.district.name}. The same seed and values always give the same data.</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {GENERATE.map(([key, label]) => <NumberField key={key} label={label} value={form.values[key]} error={form.errors[key]} onChange={(v) => form.set(key, v)} />)}
      </div>
      <TextField label="Label (optional)" maxLength={120} value={form.values.label} onChange={(v) => form.set('label', v)} />
    </FormModal>
  )
}

function ImportModal({ scenario, onClose, onDone }) {
  const { act, busy } = useAction()
  const [problems, setProblems] = useState(null)
  const zones = useRef(null)
  const candidates = useRef(null)
  const submit = async (event) => {
    event.preventDefault()
    const files = [zones.current.files[0], candidates.current.files[0]]
    if (files.some((f) => !f)) return setProblems({ message: 'Choose both files.' })
    const form = new FormData()
    form.append('zones', files[0])
    form.append('candidates', files[1])
    const { ok, result, error } = await act(() => api.importDataset(scenario.id, form), (d) => `Version ${d.version} imported and activated`)
    if (ok) onDone(result)
    else setProblems(error)
  }
  const input = (label, ref, columns) => (
    <label className="flex flex-col gap-1">
      <span className="label">{label}</span>
      <input ref={ref} type="file" accept=".csv,text/csv" className="control h-auto py-2" />
      <span className="num text-[11px] break-words text-muted">{columns}</span>
    </label>
  )
  return (
    <FormModal title="Import CSV files" submitLabel="Import" busy={busy} onClose={onClose} onSubmit={submit}>
      {problems && (
        <Notice tone="warning" title={problems.message}>
          {Array.isArray(problems.details) && <ul className="max-h-40 overflow-y-auto">{problems.details.map((d) => <li key={d}>{typeof d === 'string' ? d : d.message}</li>)}</ul>}
        </Notice>
      )}
      <p className="text-muted">Export an existing version to get files in the right format. Each file may have up to 500 rows.</p>
      {input('Demand zones', zones, 'code, name, voters, area_type, latitude, longitude')}
      {input('Candidate locations', candidates, 'code, name, building_type, capacity, operating_cost, is_accessible, risk_level, latitude, longitude')}
    </FormModal>
  )
}

const coordinates = { key: 'latitude', header: 'Coordinates', sortable: false, numeric: true, render: (r) => `${decimal(r.latitude, 4)}, ${decimal(r.longitude, 4)}` }
const RECORDS = {
  zones: [
    { key: 'code', header: 'Code' }, { key: 'name', header: 'Zone' },
    { key: 'area_type', header: 'Area', render: (r) => title(r.area_type) },
    { key: 'voters', header: 'Voters', numeric: true, render: (r) => integer(r.voters) }, coordinates,
  ],
  candidates: [
    { key: 'code', header: 'Code' }, { key: 'name', header: 'Location' },
    { key: 'capacity', header: 'Capacity', numeric: true, render: (r) => integer(r.capacity) },
    { key: 'operating_cost', header: 'Operating cost', numeric: true, render: (r) => rupees(r.operating_cost) },
    { key: 'is_accessible', header: 'Accessible', render: (r) => (r.is_accessible ? 'Yes' : 'No') },
    { key: 'risk_level', header: 'Risk', render: (r) => title(r.risk_level) }, coordinates,
  ],
}

function Records({ dataset }) {
  const [kind, setKind] = useState('zones')
  const { act, busy } = useAction()
  const records = useApi(['records', dataset.id, kind], () => api[kind](dataset.id))
  return (
    <Card title={`Records of version ${dataset.version}`} padded={false}
      actions={<Button size="sm" icon={Download} busy={busy} onClick={() => act(() => api.exportRecords(dataset.id, kind), (n) => `${n} downloaded`)}>Export CSV</Button>}>
      <Tabs label="Record type" value={kind} onChange={setKind} tabs={[['zones', `Demand zones (${dataset.zones})`], ['candidates', `Candidate locations (${dataset.candidates})`]]} />
      <Loadable request={records}>{(rows) => <DataTable key={`${dataset.id}${kind}`} caption={title(kind)} rows={rows} columns={RECORDS[kind]} />}</Loadable>
    </Card>
  )
}

export default function Datasets() {
  const { canEdit } = useAuth()
  const { scenario, reload: reloadScenario } = useScenario()
  const [dialog, setDialog] = useState(null)
  const [chosenId, setChosenId] = useState(null)
  const { act, busy } = useAction()
  const list = useApi(scenario && ['datasets', scenario.id], () => api.datasets(scenario.id))
  if (!scenario) return <><PageHeader title="Dataset Management" /><NeedsData /></>

  const writable = canEdit && scenario.status !== 'archived'
  const refresh = () => { list.reload(); reloadScenario() }
  const done = (dataset) => { setDialog(null); setChosenId(dataset?.id ?? null); refresh() }
  const run = async (request, message) => (await act(request, message)).ok && refresh()
  const buttons = writable && <>
    <Button icon={FileUp} onClick={() => setDialog('import')}>Import CSV</Button>
    <Button variant="primary" icon={Plus} onClick={() => setDialog('generate')}>Generate synthetic data</Button>
  </>
  return (
    <>
      <PageHeader title="Dataset Management" description="Versions never change once created. Every run records the version it used." actions={buttons} />
      <Loadable request={list} rows={8} empty={<div className="card"><EmptyState title="This scenario has no dataset">Generate synthetic data or import CSV files to begin.</EmptyState></div>}>
        {(datasets) => {
          const dataset = datasets.find((d) => d.id === chosenId) ?? datasets.find((d) => d.is_active) ?? datasets[0]
          return (
            <>
              <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
                <MetricCard label="Demand zones" value={integer(dataset.zones)} note={`Version ${dataset.version}`} />
                <MetricCard label="Registered voters" value={integer(dataset.voters)} />
                <MetricCard label="Candidate locations" value={integer(dataset.candidates)} />
                <MetricCard label="Total site capacity" value={integer(dataset.capacity)} note={`${decimal(dataset.capacity / dataset.voters)} places per voter`} />
              </div>
              <div className="grid items-start gap-4 xl:grid-cols-5">
                <Card title="Versions" padded={false} className="xl:col-span-3">
                  <DataTable caption="Dataset versions" rows={datasets} selectedKey={dataset.id} onRowClick={(d) => setChosenId(d.id)} pageSize={8} columns={[
                    { key: 'version', header: 'Version', render: (d) => <span className="flex items-center gap-1.5 font-medium">v{d.version}{d.is_active && <StatusBadge status="active" />}</span> },
                    { key: 'source', header: 'Source', render: (d) => <><p>{title(d.source)}{d.seed !== null && `, seed ${d.seed}`}</p><p className="text-muted">{d.label}</p></> },
                    { key: 'validation_status', header: 'Validation', render: (d) => <StatusBadge status={d.validation_status} /> },
                    { key: 'runs', header: 'Runs', numeric: true },
                    { key: 'created_at', header: 'Created', render: (d) => <span className="whitespace-nowrap">{dateTime(d.created_at)}</span> },
                    ...(writable ? [{ key: 'id', header: <span className="sr-only">Actions</span>, sortable: false, render: (d) => !d.is_active && (
                      <span className="flex justify-end" role="presentation" onClick={(e) => e.stopPropagation()}>
                        <Button size="sm" variant="quiet" disabled={busy} onClick={() => run(() => api.activateDataset(d.id), `Version ${d.version} is active`)}>Activate</Button>
                        <IconButton icon={Trash2} label={d.runs ? 'Kept because runs refer to it' : `Delete version ${d.version}`} disabled={busy || d.runs > 0} onClick={() => setDialog(d)} />
                      </span>
                    ) }] : []),
                  ]} />
                </Card>
                <Card title="Validation report" note={`Version ${dataset.version}`} className="xl:col-span-2"
                  actions={canEdit && <Button size="sm" busy={busy} onClick={() => run(() => api.validateDataset(dataset.id), 'Validation finished')}>Validate again</Button>}>
                  <ul className="flex flex-col gap-2">
                    {dataset.validation_report.map((r) => (
                      <li key={r.check} className="flex gap-2">
                        {r.status === 'valid' ? <CircleCheck size={16} className="mt-0.5 shrink-0 text-success" aria-label="Passed" /> : <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber" aria-label={title(r.status)} />}
                        <div><p className="font-medium">{r.check}</p><p className="text-[13px] text-muted">{r.message}</p></div>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-3 border-t border-line pt-2"><Facts items={[['Content checksum', dataset.checksum.slice(0, 16)]]} /></div>
                </Card>
              </div>
              <Records dataset={dataset} />
            </>
          )
        }}
      </Loadable>
      {dialog === 'generate' && <GenerateModal scenario={scenario} onClose={() => setDialog(null)} onDone={done} />}
      {dialog === 'import' && <ImportModal scenario={scenario} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.id && (
        <ConfirmModal title="Delete dataset version" confirmLabel="Delete version" busy={busy} onClose={() => setDialog(null)}
          onConfirm={async () => (await act(() => api.deleteDataset(dialog.id), 'Version deleted')).ok && done()}>
          Version {dialog.version} and its {dialog.zones + dialog.candidates} records will be deleted. It cannot be undone.
        </ConfirmModal>
      )}
    </>
  )
}
