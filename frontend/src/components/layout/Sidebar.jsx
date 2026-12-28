import { Link, NavLink } from 'react-router-dom'
import { NAVIGATION } from './navigation'

export function Sidebar({ open, onNavigate }) {
  return (
    <aside className={`fixed inset-y-0 left-0 z-30 flex w-70 flex-col border-r border-line bg-sidebar lg:static lg:flex ${open ? '' : 'max-lg:hidden'}`}>
      <Link to="/home" title="About Q-ELMS" onClick={onNavigate} className="flex h-14 items-center gap-2.5 border-b border-line px-4">
        <img src="/favicon.svg" alt="" className="size-7" />
        <div className="leading-tight">
          <p className="font-semibold">Q-ELMS</p>
          <p className="text-[11px] text-muted">Election logistics</p>
        </div>
      </Link>
      <nav aria-label="Main" className="flex-1 overflow-y-auto p-2.5">
        <ul className="flex flex-col gap-0.5">
          {NAVIGATION.map(({ path, label, icon: Icon }) => (
            <li key={path}>
              <NavLink to={path} end onClick={onNavigate}
                className={({ isActive }) => `flex items-center gap-2.5 rounded-md px-3 py-2 ${isActive ? 'bg-slate font-medium text-white' : 'hover:bg-workspace'}`}>
                <Icon size={16} aria-hidden />{label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <p className="border-t border-line px-4 py-3 text-[11px] text-muted">Voter numbers are synthetic or estimated. Quantum circuits run on a simulator.</p>
    </aside>
  )
}
