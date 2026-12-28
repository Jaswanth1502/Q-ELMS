import {
  ArrowLeftRight, Boxes, ChartNoAxesColumn, Cpu, Database, FileText, LayoutDashboard, Map as MapIcon, SlidersHorizontal,
} from 'lucide-react'

export const NAVIGATION = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/scenarios', label: 'Election Scenarios', icon: ArrowLeftRight },
  { path: '/datasets', label: 'Dataset Management', icon: Database },
  { path: '/geography', label: 'Geographical Analysis', icon: MapIcon },
  { path: '/resources', label: 'Resource Management', icon: Boxes },
  { path: '/optimisation', label: 'Optimisation Configuration', icon: SlidersHorizontal },
  { path: '/quantum', label: 'Quantum Control Centre', icon: Cpu },
  { path: '/results', label: 'Results and Comparison', icon: ChartNoAxesColumn },
  { path: '/reports', label: 'Reports and Exports', icon: FileText },
]
