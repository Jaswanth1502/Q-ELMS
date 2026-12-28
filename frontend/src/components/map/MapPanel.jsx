import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import { integer, percent, title } from '../../utils/format'

const COLOR = {
  zone: 'var(--color-slate)', uncovered: 'var(--color-amber)', station: 'var(--color-primary)', site: 'var(--color-muted)',
}

function FitBounds({ boundary }) {
  const map = useMap()
  useEffect(() => {
    const points = boundary.coordinates[0].map(([lon, lat]) => [lat, lon])
    map.fitBounds(points, { padding: [12, 12] })
    // Leaflet measures its container once; follow later layout changes.
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, boundary])
  return null
}

function Row({ label, children }) {
  return <p style={{ margin: '2px 0' }}><span className="text-muted">{label}</span> {children}</p>
}

/** Every marker comes from dataset coordinates. Marker area is proportional to voters. */
export function MapPanel({ boundary, zones = [], candidates = [], stations = [], assignments = [], uncovered, height = 460 }) {
  const [offline, setOffline] = useState(false)
  const largest = useMemo(() => Math.max(1, ...zones.map((z) => z.voters)), [zones])
  const position = useMemo(() => new Map(stations.map((s) => [s.id, [s.latitude, s.longitude]])), [stations])
  const opened = new Set(stations.map((s) => s.candidate_id))
  const closed = candidates.filter((c) => !opened.has(c.id))
  return (
    <div>
      <div style={{ height }} role="region" aria-label="District map">
        <MapContainer center={[20, 78]} zoom={5} zoomSnap={0.25} style={{ height: '100%' }} scrollWheelZoom={false}>
          <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={18}
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            eventHandlers={{ tileerror: () => setOffline(true), tileload: () => setOffline(false) }} />
          <FitBounds boundary={boundary} />
          <GeoJSON key={JSON.stringify(boundary.coordinates[0][0])} data={boundary} interactive={false}
            style={{ color: COLOR.zone, weight: 1.5, dashArray: '5 4', fillColor: COLOR.station, fillOpacity: 0.04 }} />
          {assignments.map((a) => position.has(a.station_id) && (
            <Polyline key={a.zone_id} positions={[[a.latitude, a.longitude], position.get(a.station_id)]} interactive={false}
              pathOptions={{ color: COLOR.station, weight: 1.5, opacity: 0.55 }} />
          ))}
          {zones.map((z) => (
            <CircleMarker key={`z${z.id}`} center={[z.latitude, z.longitude]} radius={3 + 6 * Math.sqrt(z.voters / largest)}
              pathOptions={{ color: '#fff', weight: 1, fillColor: uncovered?.has(z.id) ? COLOR.uncovered : COLOR.zone, fillOpacity: 0.85 }}>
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
            <CircleMarker key={`s${s.id}`} center={[s.latitude, s.longitude]} radius={9} pathOptions={{ color: '#fff', weight: 2, fillColor: COLOR.station, fillOpacity: 1 }}>
              <Popup>
                <strong>{s.code} {s.name}</strong>
                <Row label="Voters">{integer(s.assigned_voters)} of {integer(s.capacity)} ({percent(s.utilisation, 0)})</Row>
                <Row label="Staff">{s.staff}</Row><Row label="EVM sets">{s.evm}</Row><Row label="Security">{s.security}</Row>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 py-2 text-[12px]">
        {zones.length > 0 && <Legend fill={COLOR.zone}>Demand zone, sized by voters</Legend>}
        {uncovered?.size > 0 && <Legend fill={COLOR.uncovered}>Zone without a site in range</Legend>}
        {stations.length > 0 && <Legend fill={COLOR.station}>Open station</Legend>}
        {closed.length > 0 && <Legend ring={stations.length ? COLOR.site : COLOR.station}>{stations.length ? 'Site not used' : 'Candidate site'}</Legend>}
        {offline && <span className="text-muted">Background map unavailable; positions are still exact.</span>}
      </div>
    </div>
  )
}

function Legend({ fill, ring, children }) {
  return <span className="flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-full" style={ring ? { border: `2px solid ${ring}` } : { background: fill }} />{children}</span>
}

