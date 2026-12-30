import { ClipboardList, Eye, ShieldCheck } from 'lucide-react'

export const ROLES = [
  { key: 'admin', label: 'Administrator', icon: ShieldCheck, text: 'Everything a planner can do, plus accounts and the audit log. Can also sign in as planner or viewer.' },
  { key: 'planner', label: 'Planner', icon: ClipboardList, text: 'Creates scenarios, datasets and settings, and runs solvers.' },
  { key: 'viewer', label: 'Viewer', icon: Eye, text: 'Reads every page and downloads reports.' },
]
export const roleLabel = (key) => ROLES.find((r) => r.key === key)?.label ?? key
