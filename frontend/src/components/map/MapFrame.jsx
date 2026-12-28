import 'leaflet/dist/leaflet.css'
import { Layers, Navigation } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { MapContainer, TileLayer, useMap } from 'react-leaflet'
import { CheckField } from '../ui/Field'

// Elections here are Indian ones, so the map stays over India: [south, west], [north, east].
const INDIA = [[6, 67], [37.5, 98]]

// Without a glide: Leaflet fails if the page is left while one is under way.
const fit = (map, rings) => map.fitBounds(rings.flat().map(([lon, lat]) => [lat, lon]), { padding: [12, 12], animate: false })

function FitBounds({ rings }) {
  const map = useMap()
  useEffect(() => {
    fit(map, rings)
    // Leaflet measures its container once; follow later layout changes.
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, rings])
  return null
}

const MapButton = ({ icon: Icon, label, ...props }) => (
  <button type="button" aria-label={label} title={label} {...props}
    className="inline-flex size-9 items-center justify-center rounded-md border border-line bg-white text-ink hover:bg-workspace aria-expanded:bg-pale-blue">
    <Icon size={17} aria-hidden />
  </button>
)

/** The two buttons over the map: back to the starting view, and what the map shows. */
function MapControls({ homeLabel, onRecentre, options, layers, onChange }) {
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
        <MapButton icon={Navigation} label={homeLabel} onClick={onRecentre} />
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

/**
 * The street map with its two buttons. `rings` are the outlines the map starts on and returns to; keep the
 * same array between renders, because a new one moves the map.
 */
export function MapFrame({ label, homeLabel, rings, height, options, layers, onLayers, legend, children }) {
  const [map, setMap] = useState(null)
  const [offline, setOffline] = useState(false)
  return (
    <div>
      <div style={{ height }} role="region" aria-label={label} className="relative">
        {/* Whole zoom steps only: the street images are blurred at any step between. */}
        <MapContainer ref={setMap} center={[22, 80]} zoom={5} minZoom={4} maxBounds={INDIA} style={{ height: '100%' }} scrollWheelZoom={false}>
          {layers.streets && <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19}
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            eventHandlers={{ tileerror: () => setOffline(true), tileload: () => setOffline(false) }} />}
          <FitBounds rings={rings} />
          {children}
        </MapContainer>
        <MapControls homeLabel={homeLabel} options={[['streets', 'Street map'], ...options]} layers={layers} onChange={onLayers} onRecentre={() => map && fit(map, rings)} />
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line px-4 py-2 text-[12px]">
        {legend}
        {offline && layers.streets && <span className="text-muted">Background map unavailable; positions are still exact.</span>}
      </div>
    </div>
  )
}

export function Legend({ fill, ring, children }) {
  return <span className="flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-full" style={ring ? { border: `2px solid ${ring}` } : { background: fill }} />{children}</span>
}
