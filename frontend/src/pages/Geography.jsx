import { useDeferredValue, useState } from 'react'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { StateMap } from '../components/map/StateMap'
import { STATE } from '../components/map/stateText'
import { MapPanel } from '../components/map/MapPanel'
import { Card, Facts, MetricCard } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { ErrorState, Loadable, Notice, Skeleton } from '../components/ui/Feedback'
import { CheckField, RangeField, SelectField } from '../components/ui/Field'
import { Tabs } from '../components/ui/Tabs'
import { useSearchParams } from 'react-router-dom'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import { useScenario } from '../state/scenario'
import { cheapestPlan, decimal, integer, km, percent, rupees, SOLVERS } from '../utils/format'

function CoverageTable({ zones }) {
  return (
    <DataTable caption="Coverage by zone" rows={zones} rowKey={(z) => z.zone_id} columns={[
      { key: 'code', header: 'Zone' }, { key: 'name', header: 'Name' },
      { key: 'voters', header: 'Voters', numeric: true, render: (z) => integer(z.voters) },
      { key: 'candidates_in_range', header: 'Sites in range', numeric: true },
      { key: 'nearest_distance_m', header: 'Nearest site', numeric: true, render: (z) => (z.nearest_distance_m === null ? '–' : km(z.nearest_distance_m / 1000)) },
    ]} />
  )
}

function AssignmentTable({ assignments }) {
  return (
    <DataTable caption="Zone assignments" rows={assignments} rowKey={(a) => a.zone_id} columns={[
      { key: 'zone_code', header: 'Zone' }, { key: 'zone_name', header: 'Name' },
      { key: 'voters', header: 'Voters', numeric: true, render: (a) => integer(a.voters) },
      { key: 'station_code', header: 'Station' },
      { key: 'distance_m', header: 'Distance', numeric: true, render: (a) => km(a.distance_m / 1000) },
    ]} />
  )
}

function ScenarioMap() {
  const { scenario } = useScenario()
  const [radius, setRadius] = useState(5)
  const [accessible, setAccessible] = useState(false)
  const [runId, setRunId] = useState(null)
  const [tab, setTab] = useState('coverage')
  const settled = useDeferredValue(radius)
  const dataset = scenario?.dataset_id

  const district = useApi(dataset && ['district', scenario.district.id], () => api.district(scenario.district.id))
  const zones = useApi(dataset && ['zones', dataset], () => api.zones(dataset))
  const candidates = useApi(dataset && ['candidates', dataset], () => api.candidates(dataset))
  const coverage = useApi(dataset && ['coverage', dataset, settled, accessible], () => api.coverage(scenario.id, { radius_km: settled, accessible_only: accessible }))
  const [shown, setShown] = useState(null)
  if (coverage.data && coverage.data !== shown) setShown(coverage.data)
  const runs = useApi(dataset && ['plans', scenario.id], () => api.runs({ scenario_id: scenario.id, status: 'completed', limit: 200 }))
  // Only plans made from the dataset on the map can be drawn on it.
  const plans = (runs.data?.items ?? []).filter((r) => r.is_feasible && r.dataset_id === dataset)
  const plan = plans.find((r) => r.id === runId) ?? cheapestPlan(plans)
  const allocation = useApi(plan && ['allocation', plan.id], () => api.allocation(plan.id))

  if (!dataset) return <NeedsData scenario={scenario} />
  const failed = [district, zones, candidates].find((r) => r.error && !r.data)
  const current = shown?.dataset_id === dataset ? shown : null
  const uncovered = new Set((current?.zones ?? []).filter((z) => !z.candidates_in_range).map((z) => z.zone_id))
  const drawn = allocation.data

  return (
    <>
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <MetricCard label="District area" value={district.data ? `${decimal(district.data.area_km2, 1)} km²` : '–'} note={scenario.district.state} />
        <MetricCard label={`Voters within ${radius} km of a site`} value={percent(current?.covered_share)} note={current && `${integer(current.covered_voters)} of ${integer(current.voters)}`} />
        <MetricCard label="Zones without a site in range" value={integer(current?.uncovered_zones)} note={`${scenario.zones} zones in total`} />
        <MetricCard label="Mean distance to nearest site" value={km(current?.mean_nearest_km)} note="Weighted by voters" />
      </div>
      <div className="grid items-start gap-4 xl:grid-cols-4">
        <Card padded={false} title="District map" className="xl:col-span-3" note={drawn && plan ? `Plan of run ${plan.id}, ${SOLVERS[plan.solver_type].label}` : 'Dataset locations'}>
          {failed ? <ErrorState error={failed.error} onRetry={failed.reload} /> : !(district.data && zones.data && candidates.data) ? <Skeleton rows={9} className="p-4" /> : (
            <MapPanel height={540} boundary={district.data.boundary} uncovered={uncovered}
              zones={zones.data} candidates={candidates.data}
              stations={drawn?.stations} assignments={drawn?.assignments} />
          )}
        </Card>
        <div className="flex flex-col gap-4">
          <Card title="Coverage">
            <div className="flex flex-col gap-4">
              <RangeField label="Radius" text={`${radius} km`} min={0.5} max={15} step={0.5} value={radius} onChange={setRadius} />
              <CheckField label="Accessible sites only" checked={accessible} onChange={setAccessible} />
            </div>
          </Card>
          <Card title="Station plan">
            <div className="flex flex-col gap-3">
              {plan ? (
                <SelectField label="Plan" value={plan.id} onChange={(v) => setRunId(Number(v))}
                  options={plans.map((r) => [r.id, `Run ${r.id}, ${r.solver_type}${r.scope === 'subproblem' ? ' (part)' : ''}`])} />
              ) : <p className="text-[13px] text-muted">No feasible plan exists for this dataset yet.</p>}
              {plan?.scope === 'subproblem' && <Notice tone="warning">This run solved only part of the district.</Notice>}
            </div>
          </Card>
          {drawn && plan && (
            <Card title="Plan summary">
              <Facts items={[
                ['Stations', drawn.stations.length], ['Zones served', drawn.assignments.length],
                ['Longest trip', km(Math.max(0, ...drawn.assignments.map((a) => a.distance_m)) / 1000)], ['Cost', rupees(plan.objective_total)],
              ]} />
            </Card>
          )}
        </div>
      </div>
      <Card padded={false}>
        <Tabs label="Tables" value={tab} onChange={setTab} tabs={[['coverage', 'Coverage by zone'], ...(allocation.data ? [['plan', 'Zone assignments']] : [])]} />
        {tab === 'plan' && allocation.data ? <AssignmentTable assignments={allocation.data.assignments} /> : <Loadable request={current ? { data: current } : coverage}>{(c) => <CoverageTable zones={c.zones} />}</Loadable>}
      </Card>
    </>
  )
}

const VIEWS = {
  state: [STATE, 'Published polling station positions and the villages and towns they serve.'],
  scenario: ['Scenario map', "Distances and coverage are computed in PostGIS as straight lines on the earth's surface."],
}

export default function Geography() {
  const [params, setParams] = useSearchParams()
  const view = params.get('view') === 'scenario' ? 'scenario' : 'state'
  return (
    <>
      <PageHeader title="Geographical Analysis" description={VIEWS[view][1]} />
      <Tabs label="Maps" tabs={Object.entries(VIEWS).map(([key, [label]]) => [key, label])} value={view} onChange={(key) => setParams(key === 'scenario' ? { view: key } : {})} />
      {view === 'state' ? <StateMap state={STATE} /> : <ScenarioMap />}
    </>
  )
}
