import { Play, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Button, IconButton } from '../components/ui/Button'
import { Card, Facts } from '../components/ui/Card'
import { ConfirmModal, FormModal } from '../components/ui/Dialog'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { CheckField, NumberField, SelectField, TextField } from '../components/ui/Field'
import { RunsTable } from '../components/ui/RunsTable'
import { Tabs } from '../components/ui/Tabs'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { useRuns } from '../hooks/useRuns'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { useScenario } from '../state/scenario'
import { integer, SOLVERS } from '../utils/format'
import { number, text } from '../utils/validation'

const WEIGHT = { min: 0, max: 100 }
const whole = (min, max) => ({ min, max, integer: true })
const SECTIONS = {
  objective: ['Objective', [
    ['weight_distance', 'Weight: voter travel', WEIGHT], ['weight_station', 'Weight: station operation', WEIGHT],
    ['weight_staff', 'Weight: staff', WEIGHT], ['weight_evm', 'Weight: EVM sets', WEIGHT],
    ['weight_security', 'Weight: security', WEIGHT], ['weight_imbalance', 'Weight: load imbalance', WEIGHT],
    ['cost_per_voter_km', 'Travel cost (₹ per voter-km)', { min: 0, max: 1000 }],
    ['imbalance_cost_per_voter', 'Imbalance cost (₹ per voter)', { min: 0, max: 1000 }],
    ['target_utilisation', 'Target utilisation (0 to 1)', { min: 0.01, max: 1 }],
  ]],
  constraints: ['Constraints', [
    ['max_distance_km', 'Maximum travel distance (km)', { min: 0.1, max: 200 }],
    ['min_stations', 'Minimum stations', whole(1, 100)], ['max_stations', 'Maximum stations (blank for no limit)', whole(1, 100), true],
  ]],
  classical: ['Classical solver', [
    ['time_limit_seconds', 'Time limit (s)', { min: 1, max: 600 }], ['relative_gap', 'Accepted gap (0 for proven optimum)', { min: 0, max: 0.5 }],
    ['random_seed', 'Random seed', whole(0, 1_000_000_000)],
  ]],
  quantum: ['Quantum and hybrid', [
    ['max_qubits', 'Qubit limit per subproblem', whole(6, 24)], ['qaoa_layers', 'QAOA layers', whole(1, 5)], ['shots', 'Shots per circuit', whole(128, 16384)],
    ['optimiser_iterations', 'Angle optimiser iterations', whole(0, 300)], ['cvar_alpha', 'CVaR fraction of best shots', { min: 0.01, max: 1 }],
    ['candidates_per_zone', 'Candidate sites per zone', whole(2, 5)], ['refinement_rounds', 'Hybrid refinement rounds', whole(0, 5)],
  ]],
}
const FIELDS = Object.values(SECTIONS).flatMap(([, fields]) => fields)

const toBody = (v) => ({
  name: v.name, require_accessible: Boolean(v.require_accessible),
  ...Object.fromEntries(FIELDS.map(([key, , , optional]) => [key, optional && (v[key] === '' || v[key] === null) ? null : Number(v[key])])),
})

function validate(v) {
  const errors = { name: text(v.name) }
  for (const [key, , rule, optional] of FIELDS) {
    if (!(optional && (v[key] === '' || v[key] === null))) errors[key] = number(v[key], rule)
  }
  if (!errors.max_stations && v.max_stations && Number(v.max_stations) < Number(v.min_stations)) errors.max_stations = 'Must be at least the minimum'
  if (!errors.max_qubits && Number(v.max_qubits) < 2 * Number(v.candidates_per_zone)) errors.max_qubits = 'Must be at least twice the candidate sites per zone'
  return errors
}

function ConfigurationForm({ scenario, configuration, writable, onDone }) {
  const [section, setSection] = useState('objective')
  const { act, busy } = useAction()
  const form = useForm(configuration, (v) => {
    const errors = validate(v)
    // Bring the first section with a problem into view.
    const target = Object.entries(SECTIONS).find(([, [, fields]]) => fields.some(([key]) => errors[key]))
    if (target) setSection(target[0])
    return errors
  })
  const submit = form.submit(async (v) => {
    if ((await act(() => api.updateConfiguration(scenario.id, configuration.id, toBody(v)), 'Configuration saved')).ok) onDone()
  })
  return (
    <form onSubmit={submit} noValidate>
      <Tabs label="Configuration sections" value={section} onChange={setSection} tabs={Object.entries(SECTIONS).map(([key, [label]]) => [key, label])} />
      <fieldset disabled={!writable} className="flex flex-col gap-4 p-4">
        <TextField label="Configuration name" value={form.values.name} error={form.errors.name} onChange={(v) => form.set('name', v)} className="max-w-sm" />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {SECTIONS[section][1].map(([key, label]) => <NumberField key={key} label={label} value={form.values[key]} error={form.errors[key]} onChange={(v) => form.set(key, v)} />)}
        </div>
        {section === 'constraints' && <CheckField label="Use accessible sites only" checked={form.values.require_accessible} onChange={(v) => form.set('require_accessible', v)} />}
        {section === 'objective' && <p className="text-[13px] text-muted">Every term is a cost in rupees. Weights start at 1 and stress one term over the others.</p>}
        {section === 'quantum' && <p className="text-[13px] text-muted">Circuits run on a simulator. Simulation time roughly doubles with each extra qubit.</p>}
        {writable && <Button type="submit" variant="primary" busy={busy} className="self-start">Save configuration</Button>}
      </fieldset>
    </form>
  )
}

function CreateModal({ scenario, source, onClose, onDone }) {
  const { act, busy } = useAction()
  const form = useForm({ name: '' }, (v) => ({ name: text(v.name) }))
  const submit = form.submit(async (v) => {
    const { ok, result } = await act(() => api.createConfiguration(scenario.id, toBody({ ...source, name: v.name })), 'Configuration created')
    if (ok) onDone(result.id)
  })
  return (
    <FormModal title="New configuration" submitLabel="Create" busy={busy} onClose={onClose} onSubmit={submit}>
      <p className="text-muted">Starts with the values of “{source.name}”.</p>
      <TextField label="Configuration name" value={form.values.name} error={form.errors.name} onChange={(v) => form.set('name', v)} />
    </FormModal>
  )
}

function RunPanel({ scenario, configuration, writable, onStarted }) {
  const { act, busy } = useAction()
  const check = useApi(['precheck', configuration.id, configuration.updated_at, scenario.dataset_id], () => api.precheck(scenario.id, configuration.id))
  const start = async (solver) => (await act(() => api.startRun(scenario.id, { solver_type: solver, configuration_id: configuration.id }), (r) => `Run ${r.id} queued`)).ok && onStarted()
  return (
    <Card title="Check and run" note="Uses the saved configuration">
      <Loadable request={check}>
        {(c) => (
          <div className="flex flex-col gap-3">
            <Facts items={[
              ['Demand zones', integer(c.zones)], ['Candidate sites', integer(c.sites)], ['Permitted zone and site pairs', `${integer(c.permitted_pairs)} of ${integer(c.all_pairs)}`],
              ['Binary variables', integer(c.binary_variables)], ['Integer variables', integer(c.integer_variables)],
              ['Voters / site capacity', `${integer(c.voters)} / ${integer(c.capacity)}`],
            ]} />
            {c.problems.length > 0
              ? <Notice tone="warning" title="No feasible plan exists for this configuration"><ul>{c.problems.slice(0, 4).map((p) => <li key={p.message}>{p.message}</li>)}</ul></Notice>
              : <Notice>The quick checks found no obstacle. Only a solver run can confirm that a plan exists.</Notice>}
          </div>
        )}
      </Loadable>
      {writable && (
        <div className="mt-4 flex flex-col gap-2">
          <Button variant="primary" icon={Play} busy={busy} onClick={() => start('classical')}>Run classical solver</Button>
          <Button variant="dark" icon={Play} busy={busy} onClick={() => start('hybrid')}>Run hybrid solver</Button>
          <Button icon={Play} busy={busy} onClick={() => start('quantum')}>Run quantum solver</Button>
          <p className="text-[12px] text-muted">{SOLVERS.quantum.label}: solves one area of the district when the whole does not fit the qubit limit.</p>
        </div>
      )}
    </Card>
  )
}

export default function Optimisation() {
  const { canEdit } = useAuth()
  const { scenario } = useScenario()
  const [chosenId, setChosenId] = useState(null)
  const [dialog, setDialog] = useState(null)
  const { act, busy } = useAction()
  const ready = scenario?.dataset_id ? scenario : null
  const configurations = useApi(ready && ['configurations', scenario.id], () => api.configurations(scenario.id))
  const runs = useRuns(ready)
  if (!ready) return <><PageHeader title="Optimisation Configuration" /><NeedsData scenario={scenario} /></>
  const writable = canEdit && scenario.status !== 'archived'

  return (
    <>
      <PageHeader title="Optimisation Configuration" description="Set the objective, constraints and solver settings, then start a run." />
      <Loadable request={configurations} rows={8}>
        {(items) => {
          const configuration = items.find((c) => c.id === chosenId) ?? items[0]
          return (
            <>
              <div className="grid items-start gap-4 xl:grid-cols-3">
                <Card padded={false} title="Configuration" className="xl:col-span-2" actions={<>
                  <SelectField label={<span className="sr-only">Choose configuration</span>} className="w-52" value={configuration.id} onChange={(v) => setChosenId(Number(v))} options={items.map((c) => [c.id, c.name])} />
                  {writable && <Button icon={Plus} onClick={() => setDialog('create')}>New</Button>}
                  {writable && <IconButton icon={Trash2} label="Delete configuration" disabled={items.length === 1} onClick={() => setDialog('delete')} />}
                </>}>
                  <ConfigurationForm key={configuration.id} scenario={scenario} configuration={configuration} writable={writable} onDone={configurations.reload} />
                </Card>
                <RunPanel scenario={scenario} configuration={configuration} writable={writable} onStarted={runs.reload} />
              </div>
              {dialog === 'create' && <CreateModal scenario={scenario} source={configuration} onClose={() => setDialog(null)} onDone={(id) => { setDialog(null); setChosenId(id); configurations.reload() }} />}
              {dialog === 'delete' && (
                <ConfirmModal title="Delete configuration" confirmLabel="Delete" busy={busy} onClose={() => setDialog(null)}
                  onConfirm={async () => { if ((await act(() => api.deleteConfiguration(scenario.id, configuration.id), 'Configuration deleted')).ok) { setDialog(null); setChosenId(null); configurations.reload() } }}>
                  “{configuration.name}” will be deleted. Finished runs keep a copy of the values they used.
                </ConfirmModal>
              )}
            </>
          )
        }}
      </Loadable>
      <Card title="Runs of this scenario" padded={false}>
        <Loadable request={runs} isEmpty={(d) => d.items.length === 0} empty={<EmptyState title="No runs yet">Start with the classical solver. Its result is the baseline for the other two.</EmptyState>}>
          {(d) => <RunsTable runs={d.items} onChange={runs.reload} />}
        </Loadable>
      </Card>
    </>
  )
}
