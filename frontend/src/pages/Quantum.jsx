import { Play } from 'lucide-react'
import { useState } from 'react'
import { LineSeries, SampleChart } from '../components/charts/Charts'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card, Facts, MetricCard } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { SelectField } from '../components/ui/Field'
import { RunProgress } from '../components/ui/RunProgress'
import { InfoBadge, StatusBadge } from '../components/ui/StatusBadge'
import { Tabs } from '../components/ui/Tabs'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { useRuns } from '../hooks/useRuns'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { useScenario } from '../state/scenario'
import { decimal, integer, isActive, percent, rupees, seconds, SOLVERS, title } from '../utils/format'

function Launcher({ scenario, configurations, zones, writable, onStarted }) {
  const [configurationId, setConfigurationId] = useState(configurations[0].id)
  const [zoneId, setZoneId] = useState('')
  const { act, busy } = useAction()
  const body = { configuration_id: configurationId, focus_zone_id: zoneId ? Number(zoneId) : null }
  const updated = configurations.find((c) => c.id === configurationId)?.updated_at
  const preview = useApi(['preview', scenario.dataset_id, body, updated], () => api.previewQuantum(scenario.id, body))
  const start = async (solver) => {
    const request = solver === 'quantum' ? { solver_type: solver, ...body } : { solver_type: solver, configuration_id: configurationId }
    const { ok, result } = await act(() => api.startRun(scenario.id, request), (r) => `Run ${r.id} queued`)
    if (ok) onStarted(result.id)
  }
  return (
    <Card title="New experiment" note="Size of the QUBO before running it">
      <div className="flex flex-col gap-3">
        <SelectField label="Configuration" value={configurationId} onChange={(v) => setConfigurationId(Number(v))} options={configurations.map((c) => [c.id, c.name])} />
        <SelectField label="Area to solve, around zone" placeholder="Zone with the most voters" value={zoneId} onChange={setZoneId} options={zones.map((z) => [z.id, `${z.code} ${z.name}`])} />
        <Loadable request={preview} rows={5}>
          {(p) => (
            <>
              <Facts items={[
                ['Zones encoded', `${p.zone_ids.length} of ${p.total_zones}`], ['Candidate sites', p.site_ids.length],
                ['Variables (qubits)', `${p.num_variables} of ${p.max_qubits} allowed`], ['Interactions', p.num_interactions],
                ['Capacity encoding', title(p.capacity_encoding)], ['Penalty weight', rupees(p.penalty)],
              ]} />
              {p.scope === 'subproblem' && <Notice>The district does not fit the qubit limit, so a quantum run solves this area only. The hybrid solver covers the whole district.</Notice>}
            </>
          )}
        </Loadable>
        {writable && (
          <div className="flex flex-wrap gap-2">
            <Button variant="primary" icon={Play} busy={busy} disabled={!preview.data} onClick={() => start('quantum')}>Run QAOA</Button>
            <Button icon={Play} busy={busy} onClick={() => start('hybrid')}>Run hybrid</Button>
          </div>
        )}
      </div>
    </Card>
  )
}

function QuboTable({ details }) {
  const rows = [
    ...Object.entries(details.linear).map(([a, value]) => ({ id: a, first: a, second: '–', value })),
    ...details.quadratic.map(([a, b, value]) => ({ id: `${a}${b}`, first: a, second: b, value })),
  ]
  return (
    <DataTable caption="QUBO coefficients" rows={rows} columns={[
      { key: 'first', header: 'Variable', render: (r) => <span className="num">{r.first}</span> },
      { key: 'second', header: 'With', render: (r) => <span className="num">{r.second}</span> },
      { key: 'value', header: 'Coefficient (₹)', numeric: true, render: (r) => decimal(r.value) },
    ]} />
  )
}

function ExperimentDetail({ experiment }) {
  const [tab, setTab] = useState('samples')
  const request = useApi(['experiment', experiment.id], () => api.experiment(experiment.id))
  if (!experiment.shots) {
    return <Card title={`Subproblem ${experiment.sequence}`}><Notice>{title(experiment.outcome)}. Every zone had only one possible site, so no circuit was needed.</Notice></Card>
  }
  return (
    <>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Variables (qubits)" value={experiment.num_variables} note={`${experiment.num_interactions} interactions`} />
        <MetricCard label="Circuit depth" value={integer(experiment.circuit_depth)} note={`${integer(experiment.two_qubit_gates)} two-qubit gates, ${experiment.qaoa_layers} layers`} />
        <MetricCard label="Lowest energy measured" value={rupees(experiment.best_energy)} note={`Ground state ${rupees(experiment.ground_state_energy)}`} />
        <MetricCard label="Feasible shots" value={percent(experiment.feasible_shot_fraction)} note={`Random guessing ${percent(experiment.random_feasible_fraction)}`} />
      </div>
      <Loadable request={request} rows={8}>
        {({ details: d }) => (
          <div className="grid items-start gap-4 2xl:grid-cols-2">
            <Card title="Angle optimisation" note="CVaR energy at each circuit evaluation">
              {d.convergence?.length ? (
                <LineSeries label="CVaR energy by circuit evaluation" x="n" xLabel="Circuit evaluation" format={rupees} data={d.convergence.map((value, n) => ({ n: n + 1, value }))}
                  lines={[{ key: 'value', name: 'CVaR energy', color: 'var(--color-primary)' }]} />
              ) : <p className="text-muted">The angles were not optimised in this run.</p>}
            </Card>
            <Card title="Execution">
              <Facts columns={2} items={[
                ['Backend', experiment.backend_name], ['Quantum hardware', experiment.is_hardware ? 'Yes' : 'No, simulated'],
                ['Shots per circuit', integer(experiment.shots)], ['Circuits executed', experiment.circuit_evaluations],
                ['Distinct bitstrings', integer(experiment.distinct_samples)], ['Feasible candidates', integer(experiment.feasible_candidates)],
                ['Mean energy', rupees(experiment.expected_energy)], ['Duration', seconds(experiment.duration_seconds)],
                ['Best candidate, exact cost', rupees(d.best_candidate_cost)],
                ['Optimum by exhaustive search', rupees(d.exhaustive_optimum_cost)],
                ['Penalty weight', rupees(d.penalty)], ['Capacity encoding', title(d.capacity_encoding)],
              ]} />
            </Card>
            <Card padded={false} className="2xl:col-span-2">
              <Tabs label="Experiment data" value={tab} onChange={setTab} tabs={[['samples', 'Measured bitstrings'], ['qubo', 'QUBO coefficients']]} />
              {tab === 'qubo' ? <QuboTable details={d} /> : (
                <div className="grid gap-4 p-4 xl:grid-cols-2">
                  <SampleChart samples={d.top_samples} />
                  <div className="min-w-0">
                    <DataTable caption="Most frequent bitstrings" rows={d.top_samples} rowKey={(s) => s.bits} pageSize={6} columns={[
                      { key: 'bits', header: 'Bitstring', render: (s) => <span className="num">{s.bits}</span> },
                      { key: 'shots', header: 'Shots', numeric: true }, { key: 'energy', header: 'Energy', numeric: true, render: (s) => rupees(s.energy) },
                      { key: 'feasible', header: 'Feasible', render: (s) => (s.feasible ? 'Yes' : 'No') },
                    ]} />
                    <p className="num mt-2 px-3 text-[11px] break-words text-muted">Bit order: {d.variables.join(' ')}</p>
                  </div>
                </div>
              )}
            </Card>
          </div>
        )}
      </Loadable>
    </>
  )
}

function Experiments({ run }) {
  const [chosenId, setChosenId] = useState(null)
  const request = useApi(['experiments', run.id, run.status], () => api.experiments(run.id))
  if (isActive(run)) return <Card title={`Run ${run.id}`}><RunProgress run={run} /></Card>
  return (
    <Loadable request={request} rows={6} empty={<div className="card"><EmptyState title="No circuit was executed">{run.message}</EmptyState></div>}>
      {(items) => {
        const experiment = items.find((e) => e.id === chosenId) ?? items.find((e) => e.shots) ?? items[0]
        return (
          <>
            <ExperimentDetail key={experiment.id} experiment={experiment} />
            {items.length > 1 && (
              <Card title="Subproblems of this run" note={`${items.length} subproblems. Select one to inspect it.`} padded={false}>
                <DataTable caption="Subproblems" rows={items} selectedKey={experiment.id} onRowClick={(e) => setChosenId(e.id)} columns={[
                  { key: 'sequence', header: 'No.', numeric: true }, { key: 'phase', header: 'Phase', render: (e) => title(e.phase) },
                  { key: 'num_variables', header: 'Qubits', numeric: true }, { key: 'num_interactions', header: 'Interactions', numeric: true }, { key: 'circuit_depth', header: 'Depth', numeric: true },
                  { key: 'best_energy', header: 'Lowest energy', numeric: true, render: (e) => (e.shots ? rupees(e.best_energy) : '–') },
                  { key: 'feasible_shot_fraction', header: 'Feasible shots', numeric: true, render: (e) => (e.shots ? percent(e.feasible_shot_fraction) : '–') },
                  { key: 'duration_seconds', header: 'Duration', numeric: true, render: (e) => seconds(e.duration_seconds) },
                  { key: 'outcome', header: 'Outcome', render: (e) => title(e.outcome) },
                ]} />
              </Card>
            )}
          </>
        )
      }}
    </Loadable>
  )
}

export default function Quantum() {
  const { canEdit } = useAuth()
  const { scenario } = useScenario()
  const [runId, setRunId] = useState(null)
  const ready = scenario?.dataset_id ? scenario : null
  const configurations = useApi(ready && ['configurations', scenario.id], () => api.configurations(scenario.id))
  const zones = useApi(ready && ['zones', scenario.dataset_id], () => api.zones(scenario.dataset_id))
  const runs = useRuns(ready)
  if (!ready) return <><PageHeader title="Quantum Control Centre" /><NeedsData scenario={scenario} /></>
  const items = (runs.data?.items ?? []).filter((r) => r.solver_type !== 'classical')
  const run = items.find((r) => r.id === runId) ?? items[0]
  return (
    <>
      <PageHeader title="Quantum Control Centre" description="QUBO and QAOA experiments. Circuits run on the Qiskit Aer simulator, not on quantum hardware." actions={<InfoBadge>Simulator</InfoBadge>} />
      <div className="grid items-start gap-4 xl:grid-cols-4">
        <Loadable request={configurations}>
          {(c) => <Loadable request={zones}>{(z) => (
            <Launcher key={scenario.id} scenario={scenario} configurations={c} zones={z} writable={canEdit && scenario.status !== 'archived'} onStarted={(id) => { setRunId(id); runs.reload() }} />
          )}</Loadable>}
        </Loadable>
        <div className="flex min-w-0 flex-col gap-4 xl:col-span-3">
          <Loadable request={runs} rows={8}>
            {() => !run ? <div className="card"><EmptyState title="No quantum runs yet">Start an experiment to see its circuit, energies and measured bitstrings.</EmptyState></div> : (
              <>
                <div className="card flex flex-wrap items-end gap-4 px-4 py-3">
                  <SelectField label="Run" className="w-72" value={run.id} onChange={(v) => setRunId(Number(v))} options={items.map((r) => [r.id, `Run ${r.id}, ${SOLVERS[r.solver_type].label}`])} />
                  <div className="flex min-h-9 items-center gap-2"><StatusBadge status={run.status} />{run.scope && <StatusBadge status={run.scope} label={run.scope === 'full' ? 'Whole district' : 'Part of the district'} />}<span className="text-muted">{run.message}</span></div>
                </div>
                <Experiments key={run.id} run={run} />
              </>
            )}
          </Loadable>
        </div>
      </div>
    </>
  )
}
