import { LogOut, Menu, Users } from 'lucide-react'
import { Suspense, useState } from 'react'
import { Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../../state/auth'
import { useScenario } from '../../state/scenario'
import { title } from '../../utils/format'
import { Button, IconButton } from '../ui/Button'
import { ErrorState, Skeleton } from '../ui/Feedback'
import { AccessDrawer } from './AccessDrawer'
import { Sidebar } from './Sidebar'

function Header({ onMenu }) {
  const { user, logout, isAdmin } = useAuth()
  const { scenarios, scenario, select } = useScenario()
  const navigate = useNavigate()
  const [drawer, setDrawer] = useState(false)
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-header px-4">
      <span className="lg:hidden"><IconButton icon={Menu} label="Open menu" onClick={onMenu} /></span>
      <label className="flex min-w-0 flex-1 items-center gap-2">
        <span className="label max-sm:hidden">Scenario</span>
        <select aria-label="Scenario" className="control max-w-80" value={scenario?.id ?? ''} onChange={(e) => select(Number(e.target.value))} disabled={!scenario}>
          {!scenario && <option value="">No scenarios</option>}
          {scenarios.map((s) => <option key={s.id} value={s.id}>{s.name}{s.status === 'archived' ? ' (archived)' : ''}</option>)}
        </select>
      </label>
      {isAdmin && <Button icon={Users} onClick={() => setDrawer(true)}><span className="max-md:hidden">Users and audit</span></Button>}
      <div className="border-l border-line pl-3 text-right leading-tight max-sm:hidden">
        <p className="font-medium">{user.full_name}</p>
        <p className="text-[12px] text-muted">{title(user.role)}</p>
      </div>
      <IconButton icon={LogOut} label="Sign out" onClick={() => { navigate('/'); logout() }} />
      {drawer && <AccessDrawer onClose={() => setDrawer(false)} />}
    </header>
  )
}

export function AppLayout() {
  const [menu, setMenu] = useState(false)
  const { loading, error, scenarios, reload } = useScenario()
  return (
    <div className="flex h-dvh">
      <Sidebar open={menu} onNavigate={() => setMenu(false)} />
      {menu && <button type="button" aria-label="Close menu" className="fixed inset-0 z-20 bg-slate/40 lg:hidden" onClick={() => setMenu(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <Header onMenu={() => setMenu(true)} />
        <main className="flex-1 overflow-y-auto">
          <div className="mx-auto flex max-w-[1480px] flex-col gap-4 p-4 lg:p-6">
            {loading && <Skeleton rows={8} />}
            {error && scenarios.length === 0 && <ErrorState error={error} onRetry={reload} />}
            {!loading && !(error && scenarios.length === 0) && <Suspense fallback={<Skeleton rows={8} />}><Outlet /></Suspense>}
          </div>
        </main>
      </div>
    </div>
  )
}
