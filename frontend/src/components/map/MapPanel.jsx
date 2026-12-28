import 'leaflet/dist/leaflet.css'
import { Layers, Navigation } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import { CheckField } from '../ui/Field'
import { integer, percent, title } from '../../utils/format'

const COLOR = {
  zone: 'var(--color-slate)', uncovered: 'var(--color-amber)', station: 'var(--color-primary)', site: 'var(--color-muted)',
}

// Elections here are Indian ones, so the map stays over India: [south, west], [north, east].
const INDIA = [[6, 67], [37.5, 98]]

const fit = (map, boundary) => map.fitBounds(boundary.coordinates[0].map(([lon, lat]) => [lat, lon]), { padding: [12, 12] })

function FitBounds({ boundary }) {
  const map = useMap()
  useEffect(() => {
    fit(map, boundary)
    // Leaflet measures its container once; follow later layout changes.
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, boundary])
  return null
}

const MapButton = ({ icon: Icon, label, ...props }) => (
  <button type="button" aria-label={label} title={label} {...props}
    className="inline-flex size-9 items-center justify-center rounded-md border border-line bg-white text-ink hover:bg-workspace aria-expanded:bg-pale-blue">
    <Icon size={17} aria-hidden />
  </button>
)

/** The two buttons over the map: back to the whole district, and what the map shows. */
function MapControls({ onRecentre, options, layers, onChange }) {
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const close = (event) => {
      if (event.type === 'keydown' ? event.key === 'Escape' : !box.current?.contains(event.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])
  return (
    <div ref={box} className="absolute top-3 right-3 z-10 flex flex-col items-end gap-2">
      <div className="flex gap-2">
        <MapButton icon={Navigation} label="Show the whole district" onClick={onRecentre} />
        <MapButton icon={Layers} label="Map layers" aria-expanded={open} onClick={() => setOpen(!open)} />
      </div>
      {open && (
        <div role="group" aria-label="Map layers" className="card flex flex-col gap-2.5 p-3">
          {options.map(([key, label]) => <CheckField key={key} label={label} checked={layers[key]} onChange={(on) => onChange({ ...layers, [key]: on })} />)}
        </div>
      )}
    </div>
  )
}

function Row({ label, children }) {
  return <p style={{ margin: '2px 0' }}><span className="text-muted">{label}</span> {children}</p>
}

/** Every marker comes from dataset coordinates. Marker area is proportional to voters. */
export function MapPanel({ boundary, zones: allZones = [], candidates: allSites = [], stations: planStations = [], assignments: planTrips = [], uncovered, height = 460 }) {
  const [map, setMap] = useState(null)
  const [layers, setLayers] = useState({ streets: true, zones: true, sites: true, plan: true })
  const zones = layers.zones ? allZones : []
  const candidates = layers.sites ? allSites : []
  const stations = layers.plan ? planStations : []
  const assignments = layers.plan ? planTrips : []
  const options = [
    ['streets', 'Street map'],
    allZones.length > 0 && ['zones', 'Demand zones'],
    allSites.length > 0 && ['sites', 'Candidate sites'],
    planStations.length > 0 && ['plan', 'Station plan'],
  ].filter(Boolean)
  const [offline, setOffline] = useState(false)
  const largest = useMemo(() => Math.max(1, ...allZones.map((z) => z.voters)), [allZones])
  const position = useMemo(() => new Map(planStations.map((s) => [s.id, [s.latitude, s.longitude]])), [planStations])
  const opened = new Set(stations.map((s) => s.candidate_id))
  const closed = candidates.filter((c) => !opened.has(c.id))
  return (
    <div>
      <div style={{ height }} role="region" aria-label="District map" className="relative">
        {/* Whole zoom steps only: the street images are blurred at any step between. */}
        <MapContainer ref={setMap} center={[22, 80]} zoom={5} minZoom={4} maxBounds={INDIA} style={{ height: '100%' }} scrollWheelZoom={false}>
          {layers.streets && <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19}
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            eventHandlers={{ tileerror: () => setOffline(true), tileload: () => setOffline(false) }} />}
          <FitBounds boundary={boundary} />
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
        </MapContainer>
        <MapControls options={options} layers={layers} onChange={setLayers} onRecentre={() => map && fit(map, boundary)} />
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 py-2 text-[12px]">
        {zones.length > 0 && <Legend fill={COLOR.zone}>Demand zone, sized by voters</Legend>}
        {uncovered?.size > 0 && <Legend fill={COLOR.uncovered}>Zone without a site in range</Legend>}
        {stations.length > 0 && <Legend fill={COLOR.station}>Open station</Legend>}
        {closed.length > 0 && <Legend ring={stations.length ? COLOR.site : COLOR.station}>{stations.length ? 'Site not used' : 'Candidate site'}</Legend>}
        {offline && layers.streets && <span className="text-muted">Background map unavailable; positions are still exact.</span>}
      </div>
    </div>
  )
}

function Legend({ fill, ring, children }) {
  return <span className="flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-full" style={ring ? { border: `2px solid ${ring}` } : { background: fill }} />{children}</span>
}

