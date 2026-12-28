import { Link } from 'react-router-dom'
import { useScenario } from '../../state/scenario'
import { Button } from '../ui/Button'
import { EmptyState } from '../ui/Feedback'

export function PageHeader({ title, description, actions }) {
  const { scenario } = useScenario()
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <nav aria-label="Breadcrumb">
          <ol className="flex flex-wrap gap-1.5 text-[12px] text-muted">
            <li><Link to="/" className="hover:text-primary">Q-ELMS</Link></li>
            {scenario && <><li aria-hidden>/</li><li>{scenario.district.name}</li></>}
            <li aria-hidden>/</li><li aria-current="page" className="text-ink">{title}</li>
          </ol>
        </nav>
        <h1 className="mt-1 text-[20px] font-semibold">{title}</h1>
        {description && <p className="text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

/** Shown on pages that need a dataset when the scenario has none. */
export function NeedsData({ scenario }) {
  return (
    <div className="card">
      {scenario
        ? <EmptyState title="This scenario has no dataset" action={<Link to="/datasets"><Button variant="primary" tabIndex={-1}>Go to Dataset Management</Button></Link>}>Generate synthetic data or import CSV files first.</EmptyState>
        : <EmptyState title="No scenario selected" action={<Link to="/scenarios"><Button variant="primary" tabIndex={-1}>Go to Election Scenarios</Button></Link>}>Create a scenario to begin.</EmptyState>}
    </div>
  )
}
