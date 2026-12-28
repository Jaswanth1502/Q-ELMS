import L from 'leaflet'
import { useEffect } from 'react'
import { useMap } from 'react-leaflet'

const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(`--color-${name}`).trim()
/** Dots grow as the map comes closer, so the whole state stays readable. */
const size = (zoom) => Math.max(zoom < 6 ? 0.6 : 1.1, Math.min(8, (zoom - 5) * 1.05 - 1))

/**
 * District outlines and tens of thousands of dots on one canvas. React elements would be far too slow here.
 * `onPick` receives { kind: 'site' | 'zone', row } and `onDistrict` a district id.
 */
export function DotLayer({ districts, selected, sites, zones, onPick, onDistrict }) {
  const map = useMap()
  useEffect(() => {
    const color = { station: token('primary'), standIn: token('amber'), zone: token('slate'), white: token('white') }
    const renderer = L.canvas({ padding: 0.2, tolerance: 3 })
    const group = L.layerGroup()
    for (const d of districts) {
      L.geoJSON(d.boundary, {
        renderer,
        style: { renderer, color: color.zone, weight: d.id === selected ? 2.5 : 1.2, fillOpacity: 0 },
      }).on('click', () => onDistrict(d.id)).addTo(group)
    }
    const dots = []
    const dot = (row, kind, fill, extra) => {
      const marker = L.circleMarker([row[1], row[2]], { renderer, stroke: false, fillColor: fill, fillOpacity: 1, color: color.white, weight: 1.5, bubblingMouseEvents: false })
      marker.on('click', () => onPick({ kind, row })).addTo(group)
      dots.push([marker, extra])
    }
    // Zones lie under the stations and are wider, so both show where they share a position.
    for (const row of zones) dot(row, 'zone', color.zone, 1.45)
    for (const row of sites) dot(row, 'site', row[4] ? color.station : color.standIn, row[4] ? 1 : 1.8)
    const resize = () => {
      const zoom = map.getZoom()
      for (const [marker, factor] of dots) {
        marker.options.stroke = zoom >= 11
        marker.setRadius(size(zoom) * factor)
      }
    }
    resize()
    group.addTo(map)
    map.on('zoomend', resize)
    return () => {
      map.off('zoomend', resize)
      group.remove()
      renderer.remove()
    }
  }, [map, districts, selected, sites, zones, onPick, onDistrict])
  return null
}
