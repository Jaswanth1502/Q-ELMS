import { Building2, CircleCheck, IndianRupee, Route, Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BarList } from '../components/charts/Charts'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { MapPanel } from '../components/map/MapPanel'
import { DOTS_NOTE, STATE } from '../components/map/stateText'
import { StateDots } from '../components/map/StateMap'
import { Button } from '../components/ui/Button'
import { Card, Meter, MetricCard } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { EmptyState, ErrorState, Loadable, Skeleton } from '../components/ui/Feedback'
import { RunProgress } from '../components/ui/RunProgress'
import { Tabs } from '../components/ui/Tabs'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import { useScenario } from '../state/scenario'
import { COSTS, dateTime, integer, isActive, km, percent, RESOURCES, rupees, SOLVERS, title } from '../utils/format'

function Workflow({ scenario, board }) {
  const steps = [
    ['Dataset created', Boolean(scenario.dataset_id), '/datasets'],
    ['Dataset validated', ['valid', 'warning'].includes(scenario.validation_status), '/datasets'],
    ['Solver run', scenario.runs > 0, '/optimisation'],
    ['Feasible plan for the current dataset', Boolean(board.result), '/results'],
  ]
  return (
    <ol className="flex flex-col">
      {steps.map(([label, done, path], n) => (
        <li key={label} className="flex items-center gap-2.5 border-b border-line py-2 last:border-0">
          {done ? <CircleCheck size={17} className="text-success" aria-label="Done" />
            : <span className="num inline-flex size-[17px] items-center justify-center rounded-full border border-line text-[10px] text-muted">{n + 1}</span>}
          <Link to={path} className="hover:text-primary">{label}</Link>
        </li>
      ))}
    </ol>
  )
}

/** The real stations of the state first; the plan of the chosen scenario on the second tab. */
function MapCard({ scenario, run, zones, plan, district }) {
  const [view, setView] = useState('state')
  const [area, setArea] = useState(null)
  const board = useApi(view === 'state' ? ['polling-map', STATE] : null, () => api.pollingMap(STATE))
  const link = (path) => <Link to={path} className="text-primary hover:underline">Open the map page</Link>
  return (
    <Card padded={false} title={view === 'state' ? 'Polling stations and voter zones' : 'Station allocation'}
      note={view === 'state' ? DOTS_NOTE : run ? `Plan of run ${run.id}` : 'Demand zones of the active dataset'}
      actions={<>
        {view === 'state' && area && <Button size="sm" onClick={() => setArea(null)}>Show all districts</Button>}
        {link(view === 'state' ? '/geography' : '/geography?view=scenario')}
      </>}>
      <Tabs label="Dashboard maps" value={view} onChange={setView} tabs={[['state', STATE], ['scenario', scenario.name]]} />
      {view === 'state' ? (
        <Loadable request={board} rows={8}>{(data) => <StateDots data={data} district={area} onDistrict={setArea} height="min(660px, 130vw)" />}</Loadable>
      ) : !scenario.dataset_id ? <EmptyState title="No dataset yet" action={<Link to="/datasets" className="text-primary hover:underline">Create one</Link>} /> : (
        <Loadable request={district} rows={8}>
          {(d) => <MapPanel boundary={d.boundary} zones={zones ?? []} stations={plan?.stations} assignments={plan?.assignments} height={500} />}
        </Loadable>
      )}
    </Card>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { scenario, scenarios } = useScenario()
  const board = useApi(['dashboard', scenario?.id], () => api.dashboard(scenario?.id), {
    interval: (d) => (d?.recent_runs.some(isActive) ? 2500 : 15_000),
  })
  const district = useApi(scenario && ['district', scenario.district.id], () => api.district(scenario.district.id))
  const run = board.data?.best_run
  const zones = useApi(scenario?.dataset_id && ['zones', scenario.dataset_id], () => api.zones(scenario.dataset_id))
  const plan = useApi(run && ['allocation', run.id], () => api.allocation(run.id))

  if (!scenario) return <><PageHeader title="Dashboard" /><NeedsData /></>
  if (board.loading) return <><PageHeader title="Dashboard" /><Skeleton rows={8} /></>
  if (!board.data) return <><PageHeader title="Dashboard" /><div className="card"><ErrorState error={board.error} onRetry={board.reload} /></div></>
  const { result, resource_use: use, scenarios_by_status: byStatus, recent_runs: recent } = board.data

  return (
    <>
      <PageHeader title="Dashboard" description={`${scenario.name}, ${scenario.election.name}`}
        actions={<Button variant="primary" onClick={() => navigate('/optimisation')}>Start an optimisation run</Button>} />
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
        <MetricCard label="Active scenarios" value={integer(byStatus.active ?? 0)} note={`${scenarios.length} in total`} icon={CircleCheck} />
        <MetricCard label="Registered voters" value={integer(scenario.voters)} note={`${scenario.zones} demand zones`} icon={Users} />
        <MetricCard label="Stations opened" value={result ? result.stations_opened : '–'} note={`${scenario.candidates} candidate sites`} icon={Building2} />
        <MetricCard label="Mean travel distance" value={km(result?.mean_distance_km)} note={result ? `Longest ${km(result.max_distance_km)}` : 'No plan yet'} icon={Route} />
        <MetricCard label="Lowest plan cost" value={rupees(result?.objective_total)} note={run ? `${SOLVERS[run.solver_type].label}, run ${run.id}` : 'No plan yet'} icon={IndianRupee} />
      </div>

      <MapCard scenario={scenario} run={run} zones={zones.data} plan={plan.data} district={district} />

      <div className="grid items-start gap-4 xl:grid-cols-2">
        <Card title="Scenario progress"><Workflow scenario={scenario} board={board.data} /></Card>
        <Card title="Resource use" note={run ? 'Units used by the plan and usable supply' : undefined}>
          {use.length === 0 ? <p className="text-muted">Shown once a feasible plan exists.</p> : (
            <div className="flex flex-col gap-4">
              {use.map((r) => <Meter key={r.resource} label={RESOURCES[r.resource]} value={r.used} max={r.available} text={`${integer(r.used)} / ${integer(r.available)} (${percent(r.used / r.available, 0)})`} />)}
            </div>
          )}
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Plan cost by component">
          {result ? <BarList name="Cost" format={rupees} rows={COSTS.map(([key, label]) => ({ label, value: result[key] }))} />
            : <EmptyState title="No feasible plan yet">Run a solver to see how the cost is made up.</EmptyState>}
        </Card>
        <Card title="Recent runs" note="All scenarios" padded={false}>
          {recent.length === 0 ? <EmptyState title="No runs yet" /> : (
            <DataTable caption="Recent runs" rows={recent} columns={[
              { key: 'id', header: 'Run', numeric: true },
              { key: 'scenario_name', header: 'Scenario' },
              { key: 'solver_type', header: 'Solver', render: (r) => title(r.solver_type) },
              { key: 'status', header: 'Status', render: (r) => (isActive(r) ? <RunProgress run={r} /> : <StatusBadge status={r.status} />) },
              { key: 'created_at', header: 'Started', render: (r) => <span className="whitespace-nowrap">{dateTime(r.created_at)}</span> },
            ]} />
          )}
        </Card>
      </div>
    </>
  )
}
