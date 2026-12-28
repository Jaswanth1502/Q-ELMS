import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Popup } from 'react-leaflet'
import { useNavigate } from 'react-router-dom'
import { useAction } from '../../hooks/useAction'
import { useApi } from '../../hooks/useApi'
import { useForm } from '../../hooks/useForm'
import { api } from '../../services/api'
import { useAuth } from '../../state/auth'
import { useScenario } from '../../state/scenario'
import { date, integer } from '../../utils/format'
import { chosen, text } from '../../utils/validation'
import { Button } from '../ui/Button'
import { Card, Facts, MetricCard } from '../ui/Card'
import { DataTable } from '../ui/DataTable'
import { ErrorState, Notice, Skeleton } from '../ui/Feedback'
import { SelectField, TextField } from '../ui/Field'
import { DotLayer } from './DotLayer'
import { Legend, MapFrame } from './MapFrame'
import { DOTS_NOTE } from './stateText'

const Line = ({ label, children }) => <p style={{ margin: '2px 0' }}><span className="text-muted">{label}</span> {children}</p>

function SiteDetails({ row, perStation, onLoaded }) {
  const site = useApi(['polling-site', row[0]], () => api.pollingSite(row[0]))
  useEffect(onLoaded, [site.data, onLoaded])
  if (site.error) return <p>{site.error.message}</p>
  if (!site.data) return <p className="text-muted">Loading</p>
  const { stations, place, constituency, constituency_number: number, district } = site.data
  if (!stations.length) return (
    <>
      <strong>{place}</strong>
      <Line label="District">{district}</Line>
      <p style={{ margin: '6px 0 0' }}>Stand-in at the town. No official station position is published here.</p>
    </>
  )
  return (
    <>
      <strong>{stations.length === 1 ? 'Polling station' : `${stations.length} polling stations`}</strong>
      <ul style={{ margin: '4px 0', maxHeight: 120, overflowY: 'auto' }}>
        {stations.map((s) => <li key={s.number}><span className="num">{s.number}</span> {s.name}</li>)}
      </ul>
      <Line label="Constituency">{number} {constituency}</Line>
      <Line label="Voter zone">{place}</Line>
      <Line label="Voters">about {integer(stations.length * perStation)} (estimate)</Line>
      <Line label="District">{district}</Line>
      <Line label="Position">Election Commission, 2017</Line>
    </>
  )
}

function ZoneDetails({ row, district, perStation }) {
  const [, , , , name, stations, gazetteer] = row
  return (
    <>
      <strong>{name}</strong>
      <Line label="Voter zone in">{district}</Line>
      <Line label="Stations">{stations || 'None published'}</Line>
      <Line label="Voters">{stations ? `about ${integer(stations * perStation)} (estimate)` : 'Not known'}</Line>
      <Line label="Position">{gazetteer ? 'Village or town, GeoNames' : 'Taken from its polling station'}</Line>
    </>
  )
}

function PlanConstituency({ state, constituencies }) {
  const navigate = useNavigate()
  const { select, reload } = useScenario()
  const elections = useApi(['elections'], api.elections)
  const { act, busy } = useAction()
  const form = useForm({ number: '', election_id: '', name: '' }, (v) => ({ number: chosen(v.number), election_id: chosen(v.election_id), name: text(v.name) }))
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (v) => form.set(name, v) })
  const pick = (number) => {
    form.set('number', number)
    const found = constituencies.find((c) => String(c.number) === number)
    if (found) form.set('name', `${found.name}, real stations`)
  }
  const submit = form.submit(async (v) => {
    const { ok, result } = await act(() => api.planConstituency(state, v.number, { election_id: Number(v.election_id), name: v.name }), 'Scenario created from the published stations')
    if (!ok) return
    reload()
    select(result.id)
    navigate('/optimisation')
  })
  return (
    <Card title="Plan a constituency">
      <form onSubmit={submit} noValidate className="flex flex-col gap-3">
        <SelectField label="Constituency" placeholder="Choose a constituency" {...field('number')} onChange={pick}
          options={constituencies.map((c) => [c.number, `${c.number} ${c.name} (${c.stations} stations)`])} />
        <SelectField label="Election" placeholder="Choose an election" {...field('election_id')} options={(elections.data ?? []).map((e) => [e.id, e.name])} />
        <TextField label="Scenario name" {...field('name')} />
        <Button type="submit" variant="primary" busy={busy}>Create scenario</Button>
      </form>
    </Card>
  )
}

/** The map of a state with its stations, voter zones and details. `district` limits it to one district. */
export function StateDots({ data, district, onDistrict, height }) {
  const [picked, setPicked] = useState(null)
  const [layers, setLayers] = useState({ streets: true, stations: true, zones: true })
  const shown = data.districts.find((d) => d.id === district)
  const standIns = shown ? shown.stand_ins > 0 : data.districts.some((d) => d.stand_ins)
  const rings = useMemo(() => (shown ? [shown] : data.districts).flatMap((d) => d.boundary.coordinates), [data, shown])
  const only = useCallback((rows) => (district ? rows.filter((r) => r[3] === district) : rows), [district])
  const sites = useMemo(() => (layers.stations ? only(data.sites) : []), [data, layers.stations, only])
  const zones = useMemo(() => (layers.zones ? only(data.zones) : []), [data, layers.zones, only])
  const popup = useRef(null)
  // The box grows when its details arrive, so Leaflet has to place it again.
  const placePopup = useCallback(() => popup.current?.update(), [])
  // A box belongs to the view it was opened in, so it closes when the district changes.
  const pick = useCallback((dot) => setPicked({ ...dot, district }), [district])
  return (
    <MapFrame label={`Map of ${data.state}`} homeLabel={shown ? 'Show the whole district' : 'Show the whole state'} rings={rings} height={height}
      options={[['stations', 'Polling stations'], ['zones', 'Voter zones']]} layers={layers} onLayers={setLayers}
      legend={<>
        <Legend fill="var(--color-primary)">Polling station, official position</Legend>
        <Legend fill="var(--color-slate)">Voter zone</Legend>
        {standIns && <Legend fill="var(--color-amber)">Stand-in, no official position</Legend>}
      </>}>
      <DotLayer districts={data.districts} selected={district} sites={sites} zones={zones} onPick={pick} onDistrict={onDistrict} />
      {picked?.district === district && (
        <Popup ref={popup} key={`${picked.kind}${picked.row[0]}`} position={[picked.row[1], picked.row[2]]} eventHandlers={{ remove: () => setPicked((now) => (now === picked ? null : now)) }}>
          <div style={{ width: 230 }}>
            {picked.kind === 'site' ? <SiteDetails row={picked.row} perStation={data.voters_per_station} onLoaded={placePopup} />
              : <ZoneDetails row={picked.row} perStation={data.voters_per_station} district={data.districts.find((d) => d.id === picked.row[3]).name} />}
          </div>
        </Popup>
      )}
    </MapFrame>
  )
}

export function StateMap({ state }) {
  const { canEdit } = useAuth()
  const board = useApi(['polling-map', state], () => api.pollingMap(state))
  const [district, choose] = useState(null)
  const data = board.data
  const shown = data?.districts.find((d) => d.id === district)

  if (board.error && !data) return <div className="card"><ErrorState error={board.error} onRetry={board.reload} /></div>
  if (!data) return <Skeleton rows={12} />
  const sum = (key) => (shown ? shown[key] : data.districts.reduce((total, d) => total + d[key], 0))
  const where = shown?.name ?? state
  const standIns = sum('stand_ins')
  const constituencies = data.constituencies.filter((c) => !district || c.district_id === district)
  return (
    <>
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <MetricCard label="Registered voters" value={integer(shown ? shown.electors : data.electors)} note={`Electoral roll, ${date(data.roll_date)}`} />
        <MetricCard label="Polling stations on the map" value={integer(sum('stations'))} note={`At ${integer(sum('sites'))} places, positions of ${data.positions_year}`} />
        <MetricCard label="Voter zones" value={integer(sum('zones'))} note="Villages and towns" />
        <MetricCard label="Stand-ins" value={integer(standIns)} note="Towns without a published position" />
      </div>
      <div className="grid items-start gap-4 xl:grid-cols-4">
        <Card padded={false} title={where} note={DOTS_NOTE} className="xl:col-span-3"
          actions={shown && <Button size="sm" onClick={() => choose(null)}>Show all districts</Button>}>
          <StateDots data={data} district={district} onDistrict={choose} height="min(720px, 130vw)" />
        </Card>
        <div className="flex flex-col gap-4">
          <Card title="District">
            <SelectField label="Show" value={district ?? ''} placeholder="All districts" onChange={(v) => choose(v ? Number(v) : null)} options={data.districts.map((d) => [d.id, d.name])} />
          </Card>
          {canEdit && <PlanConstituency key={district ?? 'all'} state={state} constituencies={constituencies} />}
          <Card title="About these dots">
            <Facts items={[
              ['Stations in the state', integer(data.stations)],
              ['Constituencies with positions', `${data.constituencies.length} of ${data.constituencies_total}`],
              ['Voters for each station', `${data.voters_per_station}, estimate`],
            ]} />
            <p className="mt-3 text-[12px] text-muted">Station positions: Election Commission of India. Villages: GeoNames. Borders: OpenStreetMap. Stations opened or moved since {data.positions_year} are missing.</p>
          </Card>
        </div>
      </div>
      {district && shown.stations === 0 && <Notice>No official station positions are published for {shown.name}.</Notice>}
      <Card padded={false} title="Districts">
        <DataTable caption="Districts" rows={data.districts} selectedKey={district} onRowClick={(d) => choose(d.id)} columns={[
          { key: 'name', header: 'District' },
          { key: 'electors', header: 'Registered voters', numeric: true, render: (d) => integer(d.electors) },
          { key: 'stations', header: 'Stations on the map', numeric: true, render: (d) => integer(d.stations) },
          { key: 'zones', header: 'Voter zones', numeric: true, render: (d) => integer(d.zones) },
          { key: 'stand_ins', header: 'Stand-ins', numeric: true },
        ]} />
      </Card>
    </>
  )
}
