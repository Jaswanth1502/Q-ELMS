import { Boxes, ChartColumn, Database, FileText, LayoutDashboard, Map, Settings2, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Modal } from '../components/ui/Dialog'
import { useAuth } from '../state/auth'
import { ROLES } from '../utils/roles'

const STEPS = [
  ['Describe the district', 'Use the published polling stations of Andhra Pradesh, generate synthetic data, or import CSV files.'],
  ['Set the rules', 'Choose the longest trip, station limits, staff, voting machines and security.'],
  ['Run the solvers', 'Start the classical, quantum or hybrid solver and follow its progress.'],
  ['Use the plan', 'Compare the results, check them on the map and download the report.'],
]
const FEATURES = [
  [Map, 'Map', 'Station plan, coverage radius and the station of every zone'],
  [ChartColumn, 'Comparison', 'Solvers compared on an identical problem, with every constraint checked'],
  [LayoutDashboard, 'Dashboard', 'Key figures, progress and the cheapest plan on one screen'],
  [Settings2, 'Scenarios', 'Separate planning cases that never mix their data'],
  [Database, 'Datasets', 'Unchangeable versions with a validation report'],
  [Boxes, 'Resources', 'Supply and station norms for staff, machines and security'],
  [FileText, 'Reports', 'PDF, Excel, CSV, GeoJSON and JSON downloads'],
  [ShieldCheck, 'Audit log', 'A record of who did what, and when'],
]
const SOLVERS = [
  ['bg-classical', 'Classical', 'OR-Tools CP-SAT', 'Solves the whole district and can prove that no cheaper plan exists.'],
  ['bg-quantum', 'Quantum', 'QAOA on a simulator', 'Solves one area that fits the qubit limit, and shows each step.'],
  ['bg-hybrid', 'Hybrid', 'QAOA with classical steps', 'Splits the district into small quantum problems and joins the answers.'],
]

const LINK = 'inline-flex h-10 items-center justify-center rounded-md border px-4 font-medium whitespace-nowrap'
const PRIMARY = `${LINK} border-primary bg-primary text-white hover:brightness-95`
const SECONDARY = `${LINK} border-line bg-white hover:bg-workspace`

function Actions({ user }) {
  if (user) return <Link to="/" className={PRIMARY}>Open the application</Link>
  return <><Link to="/login" className={SECONDARY}>Sign in</Link><Link to="/signup" className={PRIMARY}>Sign up</Link></>
}

const List = ({ children }) => <ul className="divide-y divide-line">{children}</ul>
const Item = ({ title, text, marker }) => (
  <li className="flex gap-3 py-3 first:pt-0 last:pb-0">
    {marker}
    <div><h3 className="font-semibold">{title}</h3><p className="text-muted">{text}</p></div>
  </li>
)

/** Each header link opens one of these, so the page itself stays a single screen. */
const TOPICS = {
  how: ['How it works', () => (
    <List>{STEPS.map(([title, text], n) => <Item key={title} title={title} text={text} marker={<span className="num w-4 shrink-0 text-primary">{n + 1}</span>} />)}</List>
  )],
  features: ['Features', () => (
    <List>{FEATURES.map(([Icon, title, text]) => <Item key={title} title={title} text={text} marker={<Icon size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden />} />)}</List>
  )],
  solvers: ['Solvers', () => (
    <>
      <List>{SOLVERS.map(([color, name, method, text]) => <Item key={name} title={`${name}: ${method}`} text={text} marker={<span className={`mt-1 size-3 shrink-0 rounded-sm ${color}`} aria-hidden />} />)}</List>
      <p className="mt-4 border-t border-line pt-3 text-muted">
        Quantum circuits run on a simulator, not on quantum hardware. In our benchmarks the classical solver always found the cheapest plan or an equal one.
      </p>
    </>
  )],
  access: ['Access', () => (
    <>
      <List>{ROLES.map(({ key, label, text, icon: Icon }) => <Item key={key} title={label} text={text} marker={<Icon size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden />} />)}</List>
      <p className="mt-4 border-t border-line pt-3 text-muted">Visitors can create a viewer account. Administrators add planners and other administrators. Voter numbers are synthetic or estimated. This is not an official election service.</p>
    </>
  )],
}

export default function Home() {
  const { user } = useAuth()
  const [topic, setTopic] = useState(null)
  const [title, Content] = TOPICS[topic] ?? []
  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <header className="border-b border-line bg-header">
        <div className="flex h-16 items-center gap-3 px-5 lg:px-8">
          <span className="flex items-center gap-2.5"><img src="/favicon.svg" alt="" className="size-8" /><span className="text-[16px] font-semibold whitespace-nowrap">Q-ELMS</span></span>
          <nav aria-label="About Q-ELMS" className="ml-8 flex gap-6 max-md:hidden">
            {Object.entries(TOPICS).map(([key, [label]]) => <button key={key} type="button" aria-haspopup="dialog" className="text-muted hover:text-ink" onClick={() => setTopic(key)}>{label}</button>)}
          </nav>
          <div className="ml-auto flex gap-2"><Actions user={user} /></div>
        </div>
      </header>

      <main className="flex flex-1 items-center">
        <div className="grid w-full items-center gap-10 px-5 py-12 lg:grid-cols-[1fr_1.1fr] lg:px-8 lg:py-6">
          <div>
            <p className="font-medium text-primary">Quantum Election Logistics Management System</p>
            <h1 className="mt-3 text-[34px] leading-[1.15] font-semibold text-balance sm:text-[44px] lg:text-[clamp(36px,3.6vw,76px)]">Plan polling stations for a whole district</h1>
            <p className="mt-4 max-w-[36em] text-[clamp(17px,1.2vw,24px)] leading-relaxed text-muted">
              Q-ELMS decides where to open stations, which voters each one serves, and how many staff, voting machines and security personnel it needs.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              {user ? <Link to="/" className={PRIMARY}>Open the application</Link>
                : <><Link to="/signup" className={PRIMARY}>Create an account</Link><button type="button" aria-haspopup="dialog" className={SECONDARY} onClick={() => setTopic('how')}>See how it works</button></>}
            </div>
          </div>
          {/* As wide as its column, unless that would push it below a short window. */}
          <img src="/home/polling-day.svg" width="760" height="600" className="w-full justify-self-end lg:w-[min(100%,calc((100dvh-7rem)*760/600))]" alt="Voters queue at a polling station with a ramp, in front of a district map with station pins" />
        </div>
      </main>
      {topic && <Modal title={title} onClose={() => setTopic(null)}><Content /></Modal>}
    </div>
  )
}
