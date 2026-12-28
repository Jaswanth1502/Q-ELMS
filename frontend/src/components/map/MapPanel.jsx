import { useMemo, useState } from 'react'
import { CircleMarker, GeoJSON, Polyline, Popup } from 'react-leaflet'
import { integer, percent, title } from '../../utils/format'
import { Legend, MapFrame } from './MapFrame'

const COLOR = {
  zone: 'var(--color-slate)', uncovered: 'var(--color-amber)', station: 'var(--color-primary)', site: 'var(--color-muted)',
}

function Row({ label, children }) {
  return <p style={{ margin: '2px 0' }}><span className="text-muted">{label}</span> {children}</p>
}

/** Every marker comes from dataset coordinates. Marker area is proportional to voters. */
export function MapPanel({ boundary, zones: allZones = [], candidates: allSites = [], stations: planStations = [], assignments: planTrips = [], uncovered, height = 460 }) {
  const [layers, setLayers] = useState({ streets: true, zones: true, sites: true, plan: true })
  const zones = layers.zones ? allZones : []
  const candidates = layers.sites ? allSites : []
  const stations = layers.plan ? planStations : []
  const assignments = layers.plan ? planTrips : []
  const options = [
    allZones.length > 0 && ['zones', 'Demand zones'],
    allSites.length > 0 && ['sites', 'Candidate sites'],
    planStations.length > 0 && ['plan', 'Station plan'],
  ].filter(Boolean)
  const rings = useMemo(() => boundary.coordinates, [boundary])
  const largest = useMemo(() => Math.max(1, ...allZones.map((z) => z.voters)), [allZones])
  const position = useMemo(() => new Map(planStations.map((s) => [s.id, [s.latitude, s.longitude]])), [planStations])
  const opened = new Set(stations.map((s) => s.candidate_id))
  const closed = candidates.filter((c) => !opened.has(c.id))
  return (
    <MapFrame label="District map" homeLabel="Show the whole district" rings={rings} height={height} options={options} layers={layers} onLayers={setLayers}
      legend={<>
        {zones.length > 0 && <Legend fill={COLOR.zone}>Demand zone, sized by voters</Legend>}
        {uncovered?.size > 0 && <Legend fill={COLOR.uncovered}>Zone without a site in range</Legend>}
        {stations.length > 0 && <Legend fill={COLOR.station}>Open station</Legend>}
        {closed.length > 0 && <Legend ring={stations.length ? COLOR.site : COLOR.station}>{stations.length ? 'Site not used' : 'Candidate site'}</Legend>}
      </>}>
      <GeoJSON key={JSON.stringify(boundary.coordinates[0][0])} data={boundary} interactive={false}
        style={{ color: COLOR.zone, weight: 2, dashArray: '6 4', fill: false }} />
      {assignments.map((a) => position.has(a.station_id) && (
        <Polyline key={a.zone_id} positions={[[a.latitude, a.longitude], position.get(a.station_id)]} interactive={false}
          pathOptions={{ color: COLOR.station, weight: 2.5, opacity: 0.8 }} />
      ))}
      {zones.map((z) => (
        <CircleMarker key={`z${z.id}`} center={[z.latitude, z.longitude]} radius={4 + 6 * Math.sqrt(z.voters / largest)}
          pathOptions={{ color: '#fff', weight: 2, fillColor: uncovered?.has(z.id) ? COLOR.uncovered : COLOR.zone, fillOpacity: 1 }}>
          <Popup><strong>{z.code} {z.name}</strong><Row label="Voters">{integer(z.voters)}</Row><Row label="Area">{title(z.area_type)}</Row></Popup>
        </CircleMarker>
      ))}
      {closed.map((c) => (
        <CircleMarker key={`c${c.id}`} center={[c.latitude, c.longitude]} radius={6}
          pathOptions={{ color: stations.length ? COLOR.site : COLOR.station, weight: 2, fillColor: '#fff', fillOpacity: 1 }}>
          <Popup><strong>{c.code} {c.name}</strong><Row label="Capacity">{integer(c.capacity)} voters</Row><Row label="Risk">{title(c.risk_level)}</Row><Row label="Accessible">{c.is_accessible ? 'Yes' : 'No'}</Row></Popup>
        </CircleMarker>
      ))}
      {stations.map((s) => (
        <CircleMarker key={`s${s.id}`} center={[s.latitude, s.longitude]} radius={10} pathOptions={{ color: '#fff', weight: 3, fillColor: COLOR.station, fillOpacity: 1 }}>
          <Popup>
            <strong>{s.code} {s.name}</strong>
            <Row label="Voters">{integer(s.assigned_voters)} of {integer(s.capacity)} ({percent(s.utilisation, 0)})</Row>
            <Row label="Staff">{s.staff}</Row><Row label="EVM sets">{s.evm}</Row><Row label="Security">{s.security}</Row>
          </Popup>
        </CircleMarker>
      ))}
    </MapFrame>
  )
}
