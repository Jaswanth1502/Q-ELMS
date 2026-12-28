import { Boxes, Database, FileText, LayoutDashboard, Settings2, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../state/auth'

const SECTIONS = [['how', 'How it works'], ['features', 'Features'], ['solvers', 'Solvers'], ['access', 'Access']]
const STEPS = [
  ['Describe the district', 'Generate synthetic voter zones and polling sites, or import your own as CSV files.'],
  ['Set the rules', 'Choose the longest trip, station limits, staff, voting machines and security.'],
  ['Run the solvers', 'Start the classical, quantum or hybrid solver and follow its progress.'],
  ['Use the plan', 'Compare the results, check them on the map and download the report.'],
]
const HIGHLIGHTS = [
  { image: 'map', width: 1400, height: 947, alt: 'District map with open stations linked to the voter zones they serve', title: 'See which station serves each zone',
    text: 'The map links every voter zone to its station. Move the coverage radius to find the voters who live too far from any site.' },
  { image: 'results', width: 1400, height: 555, alt: 'Table of a hybrid, a quantum and a classical run, with a chart of their costs', title: 'Compare plans fairly',
    text: 'Solvers are compared only on an identical problem. Each plan is checked against all ten constraints by code that is separate from the solvers.' },
  { image: 'quantum', width: 1400, height: 550, alt: 'Chart of circuit energy falling as the angles are tuned', title: 'Look inside the quantum run',
    text: 'Follow a problem from its binary formulation to the circuit, the tuning of its angles and the measured answers.' },
]
const MORE = [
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
const ROLES = [
  ['Viewer', 'Reads every page and downloads reports. Every new account starts here.'],
  ['Planner', 'Also creates scenarios, datasets, settings and solver runs.'],
  ['Administrator', 'Also manages accounts and reads the audit log.'],
]

const LINK = 'inline-flex h-10 items-center justify-center rounded-md border px-4 font-medium whitespace-nowrap'
const PRIMARY = `${LINK} border-primary bg-primary text-white hover:brightness-95`
const SECONDARY = `${LINK} border-line bg-white hover:bg-workspace`

function Actions({ user }) {
  if (user) return <Link to="/" className={PRIMARY}>Open the application</Link>
  return <><Link to="/login" className={SECONDARY}>Sign in</Link><Link to="/signup" className={PRIMARY}>Sign up</Link></>
}

function Section({ id, title, intro, tinted, children }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`scroll-mt-16 border-t border-line ${tinted ? 'bg-workspace' : 'bg-white'}`}>
      <div className="mx-auto max-w-6xl px-5 py-14 sm:py-18">
        <h2 id={`${id}-title`} className="text-[26px] leading-tight font-semibold text-balance">{title}</h2>
        {intro && <p className="mt-2 max-w-2xl text-[16px] text-muted">{intro}</p>}
        <div className="mt-8">{children}</div>
      </div>
    </section>
  )
}

export default function Home() {
  const { user } = useAuth()
  return (
    <div className="min-h-dvh bg-white">
      <header className="sticky top-0 z-10 border-b border-line bg-header">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-5">
          <a href="#top" className="flex items-center gap-2.5"><img src="/favicon.svg" alt="" className="size-8" /><span className="text-[16px] font-semibold whitespace-nowrap">Q-ELMS</span></a>
          <nav aria-label="Page sections" className="ml-8 flex gap-6 max-md:hidden">
            {SECTIONS.map(([id, label]) => <a key={id} href={`#${id}`} className="text-muted hover:text-ink">{label}</a>)}
          </nav>
          <div className="ml-auto flex gap-2"><Actions user={user} /></div>
        </div>
      </header>

      <main id="top">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-12 lg:grid-cols-[1fr_1.1fr] lg:py-18">
          <div>
            <p className="font-medium text-primary">Quantum Election Logistics Management System</p>
            <h1 className="mt-3 text-[34px] leading-[1.15] font-semibold text-balance sm:text-[44px]">Plan polling stations for a whole district</h1>
            <p className="mt-4 max-w-xl text-[17px] leading-relaxed text-muted">
              Q-ELMS decides where to open stations, which voters each one serves, and how many staff, voting machines and security personnel it needs.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              {user ? <Link to="/" className={PRIMARY}>Open the application</Link>
                : <><Link to="/signup" className={PRIMARY}>Create an account</Link><a href="#how" className={SECONDARY}>See how it works</a></>}
            </div>
          </div>
          <img src="/home/polling-day.svg" width="760" height="600" className="w-full" alt="Voters queue at a polling station with a ramp, in front of a district map with station pins" />
        </div>

        <Section id="how" tinted title="From district data to a checked plan in four steps">
          <ol className="grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(([title, text], n) => (
              <li key={title} className="border-t-2 border-slate pt-3">
                <p className="num text-muted">{n + 1}</p>
                <h3 className="mt-1 text-[16px] font-semibold">{title}</h3>
                <p className="mt-1 text-muted">{text}</p>
              </li>
            ))}
          </ol>
          <figure className="mt-12">
            <img src="/home/dashboard.webp" width="2000" height="1265" loading="lazy" className="h-auto w-full rounded-lg border border-line"
              alt="Q-ELMS dashboard with voters, stations, travel distance, plan cost, map and resource use" />
            <figcaption className="mt-2 text-[13px] text-muted">The dashboard of a synthetic district with 40 voter zones.</figcaption>
          </figure>
        </Section>

        <Section id="features" title="What you can do with it">
          <div className="flex flex-col gap-14">
            {HIGHLIGHTS.map(({ image, width, height, alt, title, text }, n) => (
              <div key={image} className="grid items-center gap-6 lg:grid-cols-5 lg:gap-12">
                <div className={`lg:col-span-2 ${n % 2 ? 'lg:order-2' : ''}`}>
                  <h3 className="text-[20px] font-semibold">{title}</h3>
                  <p className="mt-2 text-[15px] leading-relaxed text-muted">{text}</p>
                </div>
                <img src={`/home/${image}.webp`} width={width} height={height} alt={alt} loading="lazy" className="h-auto w-full rounded-lg border border-line lg:col-span-3" />
              </div>
            ))}
          </div>
          <ul className="mt-14 grid gap-x-10 border-t border-line sm:grid-cols-2">
            {MORE.map(([Icon, title, text]) => (
              <li key={title} className="flex gap-3 border-b border-line py-4">
                <Icon size={18} className="mt-0.5 shrink-0 text-primary" aria-hidden />
                <div><h3 className="font-semibold">{title}</h3><p className="text-muted">{text}</p></div>
              </li>
            ))}
          </ul>
        </Section>

        <Section id="solvers" tinted title="Three ways to solve the same problem"
          intro="In our benchmarks the classical solver always found the cheapest plan or an equal one. Q-ELMS shows this openly and claims no quantum advantage.">
          <div className="card divide-y divide-line">
            {SOLVERS.map(([color, name, method, text]) => (
              <div key={name} className="grid gap-x-6 gap-y-1 p-5 md:grid-cols-[1fr_1.2fr_2.6fr] md:items-baseline">
                <h3 className="flex items-center gap-2.5 text-[16px] font-semibold"><span className={`size-3 rounded-sm ${color}`} aria-hidden />{name}</h3>
                <p>{method}</p>
                <p className="text-muted">{text}</p>
              </div>
            ))}
          </div>
        </Section>

        <Section id="access" title="Accounts and roles">
          <div className="grid items-start gap-10 lg:grid-cols-2">
            <dl className="divide-y divide-line border-y border-line">
              {ROLES.map(([role, text]) => <div key={role} className="grid gap-1 py-4 sm:grid-cols-[9rem_1fr]"><dt className="font-semibold">{role}</dt><dd className="text-muted">{text}</dd></div>)}
            </dl>
            <div className="rounded-lg bg-slate p-7 text-white">
              <h3 className="text-[20px] font-semibold">{user ? `You are signed in as ${user.full_name}` : 'Look around with a viewer account'}</h3>
              <p className="mt-2 text-white/85">{user ? 'Continue with your scenarios, plans and reports.' : 'You need a name, a username and a password. No email address is asked for.'}</p>
              <div className="mt-5 flex flex-wrap gap-3 text-ink"><Actions user={user} /></div>
            </div>
          </div>
        </Section>
      </main>

      <footer className="border-t border-line bg-workspace">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-5 py-6 text-[13px] text-muted">
          <p className="font-medium text-ink">Q-ELMS, Quantum Election Logistics Management System</p>
          <p>All election data is synthetic. Quantum circuits run on a simulator, not on quantum hardware. This is not an official election service.</p>
        </div>
      </footer>
    </div>
  )
}
