import { CircleCheck, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { BarList, LineSeries } from '../components/charts/Charts'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Card, Facts } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { SelectField } from '../components/ui/Field'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import { useScenario } from '../state/scenario'
import { COSTS, decimal, integer, km, percent, rupees, seconds, signedPercent, SOLVERS, title } from '../utils/format'

const CONSTRAINTS = {
  C1: 'Every zone has exactly one station', C2: 'Zones use open stations only', C3: 'Station capacity', C4: 'Maximum travel distance',
  C5: 'Number of stations', C6: 'Minimum resources per station', C7: 'Maximum resources per station', C8: 'Total resources available',
  C9: 'Valid whole-number values', C10: 'Accessible sites, when required',
}

function Constraints({ result }) {
  const broken = Object.groupBy(result.violations, (v) => v.constraint)
  const reasons = result.details.reasons ?? []
  if (!result.is_feasible && result.violations.length === 0) {
    return <Notice tone="warning" title="No feasible plan">{(reasons.length ? reasons : [title(result.solver_status)]).join('. ')}</Notice>
  }
  return (
    <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
      {Object.entries(CONSTRAINTS).map(([key, label]) => (
        <li key={key} className="flex gap-2">
          {broken[key] ? <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber" aria-label="Broken" />
            : result.is_feasible ? <CircleCheck size={16} className="mt-0.5 shrink-0 text-success" aria-label="Satisfied" />
              : <span className="mt-0.5 w-4 shrink-0 text-center text-muted" aria-label="Not reported">–</span>}
          <div><p>{label}</p>{broken[key]?.slice(0, 3).map((v) => <p key={v.message} className="text-[12px] text-muted">{v.message}</p>)}</div>
        </li>
      ))}
    </ul>
  )
}

function RunDetail({ run }) {
  const result = useApi(['result', run.run_id], () => api.result(run.run_id))
  const plan = useApi(run.is_feasible && ['allocation', run.run_id], () => api.allocation(run.run_id))
  return (
    <Loadable request={result} rows={8}>
      {(r) => {
        const history = r.details.history ?? []
        const repair = r.details.repair
        return (
          <>
            <div className="grid items-start gap-4 xl:grid-cols-2">
              <Card title={`Constraint check of run ${run.run_id}`} note={r.scope === 'full' ? 'All constraints of the original problem, checked independently of the solver' : `Checked for the ${r.details.zone_ids.length} encoded zones only`}>
                <Constraints result={r} />
              </Card>
              <Card title="Solver details">
                <Facts items={[
                  ['Outcome', title(r.solver_status)], ['Solve time', seconds(r.solve_seconds)],
                  r.best_bound !== null && ['Proven lower bound', rupees(r.best_bound)], r.relative_gap !== null && ['Remaining gap', percent(r.relative_gap, 2)],
                  r.details.statistics?.branches !== undefined && ['Branches / conflicts', `${integer(r.details.statistics.branches)} / ${integer(r.details.statistics.conflicts)}`],
                  r.details.subproblems !== undefined && ['Quantum subproblems', r.details.subproblems],
                  r.details.zones_placed_by_quantum !== undefined && ['Zones placed from circuit samples or presolve', r.details.zones_placed_by_quantum],
                  r.details.refinements_accepted !== undefined && ['Refinements accepted', r.details.refinements_accepted],
                  repair && ['Classical repair', Object.values(repair).some(Boolean) ? Object.entries(repair).filter(([, n]) => n).map(([k, n]) => `${title(k)}: ${n}`).join(', ') : 'Not needed'],
                  r.details.reference_cost && ['Optimum of this area, exhaustive', rupees(r.details.reference_cost)],
                ]} />
              </Card>
              {r.is_feasible && <Card title="Cost by component"><BarList name="Cost" format={rupees} rows={COSTS.map(([key, label]) => ({ label, value: r[key] }))} /></Card>}
              {r.is_feasible && history.length > 1 && (run.solver_type === 'classical' ? (
                <Card title="Search progress" note="Best plan and proven bound over time">
                  <LineSeries label="Best plan cost and lower bound over time" x="seconds" xLabel="Seconds" data={history} format={rupees} formatX={(v) => decimal(v, 2)}
                    lines={[{ key: 'objective', name: 'Best plan', color: 'var(--color-primary)', step: true }, { key: 'bound', name: 'Lower bound', color: 'var(--color-amber)', step: true }]} />
                </Card>
              ) : (
                <Card title="Refinement progress" note="Plan cost after construction and each accepted refinement">
                  <LineSeries label="Plan cost by accepted change" x="n" xLabel="Accepted changes" data={history.map((h, n) => ({ n, objective: h.objective }))} format={rupees}
                    lines={[{ key: 'objective', name: 'Plan cost', color: 'var(--color-primary)', step: true }]} />
                </Card>
              ))}
            </div>
            {r.is_feasible && (
              <Card title="Stations and resources" note={r.scope === 'full' ? undefined : 'Part of the district only'} padded={false}>
                <Loadable request={plan}>
                  {(p) => (
                    <DataTable caption="Stations" rows={p.stations} columns={[
                      { key: 'code', header: 'Site' }, { key: 'name', header: 'Location' }, { key: 'risk_level', header: 'Risk', render: (s) => title(s.risk_level) },
                      { key: 'assigned_voters', header: 'Voters', numeric: true, render: (s) => integer(s.assigned_voters) }, { key: 'capacity', header: 'Capacity', numeric: true, render: (s) => integer(s.capacity) },
                      { key: 'utilisation', header: 'Use', numeric: true, render: (s) => percent(s.utilisation, 0) },
                      { key: 'staff', header: 'Staff', numeric: true }, { key: 'evm', header: 'EVM sets', numeric: true }, { key: 'security', header: 'Security', numeric: true },
                    ]} />
                  )}
                </Loadable>
              </Card>
            )}
          </>
        )
      }}
    </Loadable>
  )
}

function Comparison({ groups }) {
  const [checksum, setChecksum] = useState(null)
  const [runId, setRunId] = useState(null)
  const group = groups.find((g) => g.instance_checksum === checksum) ?? groups[0]
  const run = group.runs.find((r) => r.run_id === runId) ?? group.runs.find((r) => r.run_id === group.baseline_run_id) ?? group.runs[0]
  const plans = group.runs.filter((r) => r.is_feasible && r.scope === 'full')
  // One bar per solver: its lowest-cost plan for this instance.
  const best = Object.keys(SOLVERS).map((type) => plans.filter((r) => r.solver_type === type).sort((a, b) => a.objective_total - b.objective_total)[0]).filter(Boolean)
  return (
    <>
      <Card title="Runs on the same instance" padded={false} note="Same dataset version, resources, objective and constraints"
        actions={<SelectField label={<span className="sr-only">Instance</span>} className="w-80" value={group.instance_checksum} onChange={(v) => { setChecksum(v); setRunId(null) }}
          options={groups.map((g) => [g.instance_checksum, `Dataset v${g.dataset_version}, ${g.max_distance_km} km limit, ${g.runs.length} runs (${g.instance_checksum.slice(0, 6)})`])} />}>
        <DataTable caption="Comparison" rows={group.runs} rowKey={(r) => r.run_id} selectedKey={run.run_id} onRowClick={(r) => setRunId(r.run_id)} columns={[
          { key: 'run_id', header: 'Run', numeric: true }, { key: 'solver_type', header: 'Solver', render: (r) => SOLVERS[r.solver_type].label },
          { key: 'scope', header: 'Scope', render: (r) => <StatusBadge status={r.scope} label={r.scope === 'full' ? 'Whole district' : 'Part only'} /> },
          { key: 'is_feasible', header: 'Validation', render: (r) => <StatusBadge status={r.is_feasible ? 'feasible' : 'infeasible'} /> },
          { key: 'objective_total', header: 'Cost', numeric: true, render: (r) => rupees(r.objective_total) },
          { key: 'vs_classical', header: 'vs CP-SAT', numeric: true, render: (r) => (r.run_id === group.baseline_run_id ? 'Baseline' : signedPercent(r.vs_classical)) },
          { key: 'stations_opened', header: 'Stations', numeric: true, render: (r) => (r.is_feasible ? r.stations_opened : '–') },
          { key: 'mean_distance_km', header: 'Mean distance', numeric: true, render: (r) => km(r.mean_distance_km) },
          { key: 'solve_seconds', header: 'Solve time', numeric: true, render: (r) => seconds(r.solve_seconds) },
        ]} />
      </Card>
      {best.length > 0 && (
        <div className="grid items-start gap-4 xl:grid-cols-2">
          <Card title="Cost by solver" note="Lowest-cost plan for the whole district"><BarList name="Plan cost" labelWidth={180} format={rupees} rows={best.map((r) => ({ label: SOLVERS[r.solver_type].label, value: r.objective_total, color: SOLVERS[r.solver_type].color }))} /></Card>
          <Card title="Solve time by solver" note="Time to reach those plans"><BarList name="Solve time" labelWidth={180} format={seconds} rows={best.map((r) => ({ label: SOLVERS[r.solver_type].label, value: r.solve_seconds, color: SOLVERS[r.solver_type].color }))} /></Card>
        </div>
      )}
      <Notice>
        {group.baseline_run_id
          ? `The baseline is CP-SAT run ${group.baseline_run_id}${group.baseline_proven_optimal ? ', which is proven optimal, so no plan can cost less.' : ', which is not proven optimal.'} `
          : 'There is no feasible CP-SAT run for this instance, so relative costs are not shown. '}
        Runs that cover part of the district are not ranked. Quantum circuits were simulated, so solve times say nothing about quantum hardware.
      </Notice>
      <RunDetail key={run.run_id} run={run} />
    </>
  )
}

export default function Results() {
  const { scenario } = useScenario()
  const groups = useApi(scenario?.dataset_id && ['comparison', scenario.id], () => api.comparison(scenario.id))
  if (!scenario?.dataset_id) return <><PageHeader title="Results and Comparison" /><NeedsData scenario={scenario} /></>
  return (
    <>
      <PageHeader title="Results and Comparison" description="Only runs on an identical instance are compared with each other." />
      <Loadable request={groups} rows={8} empty={<div className="card"><EmptyState title="No finished runs">Start a run on the Optimisation Configuration page.</EmptyState></div>}>
        {(items) => <Comparison key={scenario.id} groups={items} />}
      </Loadable>
    </>
  )
}
