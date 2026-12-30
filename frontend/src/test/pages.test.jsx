import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createPortal } from 'react-dom'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import App from '../App'
import Datasets from '../pages/Datasets'
import Geography from '../pages/Geography'
import Optimisation from '../pages/Optimisation'
import Quantum from '../pages/Quantum'
import Reports from '../pages/Reports'
import Resources from '../pages/Resources'
import Results from '../pages/Results'
import Scenarios from '../pages/Scenarios'
import { api } from '../services/api'
import { AuthProvider } from '../state/AuthProvider'
import { NotificationProvider } from '../state/NotificationProvider'
import { renderPage, scenario } from './render'

vi.mock('../services/api', () => {
  const calls = {}
  return { api: new Proxy(calls, { get: (target, name) => (target[name] ??= vi.fn()) }) }
})

// The test browser has no canvas, so buttons outside the map stand in for the dots.
vi.mock('../components/map/DotLayer', () => ({
  DotLayer: ({ sites, zones, onPick }) => createPortal([['site', sites], ['zone', zones]].flatMap(([kind, rows]) =>
    rows.map((row) => <button key={kind + row[0]} onClick={() => onPick({ kind, row })}>{`${kind} ${row[0]}`}</button>)), document.body),
}))

const configuration = {
  id: 3, scenario_id: 1, name: 'Standard', updated_at: 'now', require_accessible: false, max_stations: null, min_stations: 1,
  weight_distance: 1, weight_station: 1, weight_staff: 1, weight_evm: 1, weight_security: 1, weight_imbalance: 1, cost_per_voter_km: 6,
  imbalance_cost_per_voter: 1, target_utilisation: 0.75, max_distance_km: 10, time_limit_seconds: 30, relative_gap: 0, random_seed: 42,
  qaoa_layers: 2, shots: 2048, max_qubits: 14, optimiser_iterations: 60, cvar_alpha: 0.25, candidates_per_zone: 3, refinement_rounds: 2,
}
const precheck = { zones: 10, sites: 5, permitted_pairs: 40, all_pairs: 50, binary_variables: 45, integer_variables: 15, voters: 9000, capacity: 15000, problems: [] }

beforeEach(() => {
  vi.clearAllMocks()
  api.runs.mockResolvedValue({ items: [], total: 0 })
  api.configurations.mockResolvedValue([configuration])
  api.precheck.mockResolvedValue(precheck)
})

const renderApp = (path) => render(
  <MemoryRouter initialEntries={[path]}><NotificationProvider><AuthProvider><App /></AuthProvider></NotificationProvider></MemoryRouter>,
)

test('visitors start on the home page and can create an account', async () => {
  api.signupStatus.mockResolvedValue({ enabled: true })
  renderApp('/')
  expect(await screen.findByRole('heading', { level: 1, name: /Plan polling stations/ })).toBeInTheDocument()
  expect(api.scenarios).not.toHaveBeenCalled()
  for (const topic of ['How it works', 'Features', 'Solvers', 'Access']) {
    await userEvent.click(screen.getByRole('button', { name: topic }))
    expect(screen.getByRole('dialog', { name: topic })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
  }
  await userEvent.click(screen.getByRole('link', { name: 'Create an account' }))
  await userEvent.type(await screen.findByLabelText('Full name'), 'New Person')
  expect(screen.queryByRole('radio')).not.toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Username or email'), 'new.person')
  await userEvent.type(screen.getByLabelText('Password'), 'long-enough-1')
  await userEvent.type(screen.getByLabelText('Repeat password'), 'different')
  await userEvent.click(screen.getByRole('button', { name: 'Sign up' }))
  expect(screen.getByLabelText('Repeat password')).toBeInvalid()
  expect(api.signup).not.toHaveBeenCalled()
  await userEvent.clear(screen.getByLabelText('Repeat password'))
  await userEvent.type(screen.getByLabelText('Repeat password'), 'long-enough-1')
  api.signup.mockResolvedValue({ access_token: 't', user: { id: 2, full_name: 'New Person', role: 'viewer', requested_role: null } })
  api.scenarios.mockResolvedValue([])
  await userEvent.click(screen.getByRole('button', { name: 'Sign up' }))
  expect(api.signup).toHaveBeenCalledWith({ full_name: 'New Person', username: 'new.person', password: 'long-enough-1' })
  expect(await screen.findByRole('navigation', { name: 'Main' })).toBeInTheDocument()
  expect(await screen.findByRole('heading', { level: 1, name: 'Dashboard' })).toBeInTheDocument()
})

test('the sign-up page says when sign-up is switched off', async () => {
  api.signupStatus.mockResolvedValue({ enabled: false })
  renderApp('/signup')
  expect(await screen.findByText('Sign-up is switched off')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Sign up' })).not.toBeInTheDocument()
})

test('signing in shows a failure, then the application', async () => {
  api.login.mockRejectedValueOnce(new Error('The username or password is not correct.'))
  renderApp('/login')
  await userEvent.click(await screen.findByRole('button', { name: 'Sign in' }))
  expect(screen.getByLabelText('Username or email')).toBeInvalid()
  expect(screen.getAllByRole('radio').map((r) => r.value)).toEqual(['admin', 'planner', 'viewer'])
  expect(screen.getByText(/Choose your role/, { selector: 'fieldset p' })).toBeInTheDocument()
  expect(api.login).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('radio', { name: 'Planner' }))
  await userEvent.type(screen.getByLabelText('Username or email'), 'planner')
  await userEvent.type(screen.getByLabelText('Password'), 'secret')
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('not correct')
  expect(api.login).toHaveBeenCalledWith({ role: 'planner', username: 'planner', password: 'secret' })
  api.login.mockResolvedValue({ access_token: 't', user: { id: 1, full_name: 'P', role: 'planner' } })
  api.scenarios.mockResolvedValue([])
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(within(await screen.findByRole('navigation', { name: 'Main' })).getAllByRole('link')).toHaveLength(9)
  expect(await screen.findByText('No scenario selected')).toBeInTheDocument()
})

test('a scenario needs valid input before it is created', async () => {
  api.scenarios.mockResolvedValue([scenario])
  api.elections.mockResolvedValue([{ id: 1, name: 'General', polling_date: '2027-04-18' }])
  api.districts.mockResolvedValue([{ id: 1, name: 'Kaveri', state: 'K' }])
  api.createScenario.mockResolvedValue({ id: 9 })
  renderPage(<Scenarios />)
  await userEvent.click(await screen.findByRole('button', { name: 'Create scenario' }))
  const dialog = screen.getByRole('dialog')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create scenario' }))
  expect(api.createScenario).not.toHaveBeenCalled()
  await userEvent.type(within(dialog).getByLabelText('Scenario name'), 'North')
  await within(dialog).findByRole('option', { name: /Kaveri/ })
  await userEvent.selectOptions(within(dialog).getByLabelText('Election'), '1')
  await userEvent.selectOptions(within(dialog).getByLabelText('District'), '1')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create scenario' }))
  await waitFor(() => expect(api.createScenario).toHaveBeenCalledWith({ name: 'North', description: '', election_id: 1, district_id: 1 }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
})

test('viewers see no editing controls', async () => {
  api.scenarios.mockResolvedValue([scenario])
  const { unmount } = renderPage(<Scenarios />, { role: 'viewer' })
  await screen.findAllByText('Pilot')
  expect(screen.queryByRole('button', { name: /Create|Delete|Edit/ })).not.toBeInTheDocument()
  unmount()
  renderPage(<Optimisation />, { role: 'viewer' })
  expect(await screen.findByLabelText('Configuration name')).toBeDisabled()
  expect(screen.queryByRole('button', { name: /Run / })).not.toBeInTheDocument()
})

test('an empty scenario explains the first step', async () => {
  api.datasets.mockResolvedValue([])
  renderPage(<Datasets />, { selected: { ...scenario, dataset_id: null } })
  expect(await screen.findByText('This scenario has no dataset')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Generate synthetic data' })).toBeEnabled()
})

test('a configuration error opens the section that contains it', async () => {
  renderPage(<Optimisation />)
  await userEvent.click(await screen.findByRole('tab', { name: 'Constraints' }))
  await userEvent.clear(screen.getByLabelText('Maximum travel distance (km)'))
  await userEvent.click(screen.getByRole('tab', { name: 'Classical solver' }))
  await userEvent.click(screen.getByRole('button', { name: 'Save configuration' }))
  expect(screen.getByLabelText('Maximum travel distance (km)')).toBeInvalid()
  expect(api.updateConfiguration).not.toHaveBeenCalled()
  await userEvent.type(screen.getByLabelText('Maximum travel distance (km)'), '7')
  api.updateConfiguration.mockResolvedValue(configuration)
  await userEvent.click(screen.getByRole('button', { name: 'Save configuration' }))
  await waitFor(() => expect(api.updateConfiguration).toHaveBeenCalledWith(1, 3, expect.objectContaining({ max_distance_km: 7, max_stations: null })))
})

test('starting a run sends the chosen solver, and known obstacles are shown', async () => {
  api.precheck.mockResolvedValue({ ...precheck, problems: [{ message: 'Zone 4 has no permitted site' }] })
  api.startRun.mockResolvedValue({ id: 12 })
  renderPage(<Optimisation />)
  expect(await screen.findByText('Zone 4 has no permitted site')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Run hybrid solver' }))
  expect(api.startRun).toHaveBeenCalledWith(1, { solver_type: 'hybrid', configuration_id: 3 })
  expect(await screen.findByText('Run 12 queued')).toBeInTheDocument()
})

test('results rank whole-district plans only and state what the baseline proves', async () => {
  const run = { is_feasible: true, scope: 'full', solver_status: 'optimal', stations_opened: 4, mean_distance_km: 2, solve_seconds: 1 }
  api.comparison.mockResolvedValue([{
    instance_checksum: 'abcdef123', dataset_version: 1, max_distance_km: 10, baseline_run_id: 1, baseline_proven_optimal: true,
    runs: [
      { ...run, run_id: 3, solver_type: 'quantum', scope: 'subproblem', objective_total: 50, vs_classical: null },
      { ...run, run_id: 2, solver_type: 'hybrid', objective_total: 1100, vs_classical: 0.1 },
      { ...run, run_id: 1, solver_type: 'classical', objective_total: 1000, vs_classical: 0 },
    ],
  }])
  api.result.mockResolvedValue({
    ...run, violations: [], objective_total: 1000, best_bound: 1000, relative_gap: 0, details: { history: [], reasons: [] },
    distance_cost: 400, station_cost: 300, staff_cost: 100, evm_cost: 100, security_cost: 50, imbalance_cost: 50,
  })
  api.allocation.mockResolvedValue({ stations: [], assignments: [] })
  renderPage(<Results />)
  expect(await screen.findByText('+10.00%')).toBeInTheDocument()
  expect(screen.getByText('Part only')).toBeInTheDocument()
  expect(screen.getByText(/proven optimal, so no plan can cost less/)).toBeInTheDocument()
  expect(screen.getByRole('figure', { name: /^Plan cost/ })).toHaveAccessibleName(/Classical.*Hybrid/)
  expect(screen.getByRole('figure', { name: /^Plan cost/ })).not.toHaveAccessibleName(/Quantum/)
})

test('the quantum page previews the QUBO and names the simulator', async () => {
  api.zones.mockResolvedValue([{ id: 7, code: 'Z001', name: 'Alpha' }])
  api.previewQuantum.mockResolvedValue({ scope: 'subproblem', zone_ids: [7, 8], total_zones: 10, site_ids: [1, 2], num_variables: 12, max_qubits: 14, num_interactions: 20, capacity_encoding: 'pairwise', penalty: 500 })
  api.startRun.mockResolvedValue({ id: 4 })
  renderPage(<Quantum />)
  expect(await screen.findByText('12 of 14 allowed')).toBeInTheDocument()
  expect(screen.getByText(/not on quantum hardware/)).toBeInTheDocument()
  await userEvent.selectOptions(screen.getByLabelText('Area to solve, around zone'), '7')
  await waitFor(() => expect(screen.getByRole('button', { name: 'Run QAOA' })).toBeEnabled())
  await userEvent.click(screen.getByRole('button', { name: 'Run QAOA' }))
  expect(api.startRun).toHaveBeenCalledWith(1, { solver_type: 'quantum', configuration_id: 3, focus_zone_id: 7 })
})

test('norms are checked against each other', async () => {
  api.dashboard.mockResolvedValue({ resource_use: [], best_run: null })
  api.resources.mockResolvedValue(['staff', 'evm', 'security'].map((resource) => ({
    resource, inventory: [], total: 10, available: 5, unit_cost: 1, minimum_needed: 8,
    norm: { min_per_station: 4, voters_per_unit: 300, max_per_station: 30, high_risk_extra: 0 },
  })))
  renderPage(<Resources />)
  expect(await screen.findByText('Supply is too low for any plan')).toBeInTheDocument()
  const maximum = screen.getByLabelText('Maximum per station')
  await userEvent.clear(maximum)
  await userEvent.type(maximum, '3')
  await userEvent.click(screen.getByRole('button', { name: 'Save norms' }))
  expect(maximum).toBeInvalid()
  expect(api.setNorm).not.toHaveBeenCalled()
})

test('a failed export is reported', async () => {
  api.reports.mockResolvedValue([])
  api.runs.mockResolvedValue({ items: [{ id: 1, scope: 'full', is_feasible: true, solver_type: 'classical', objective_total: 9, instance_checksum: 'abc', configuration_name: 'S', dataset_version: 1, stations_opened: 2 }], total: 1 })
  api.exportAllocation.mockRejectedValue(new Error('Disk full'))
  renderPage(<Reports />)
  await userEvent.click((await screen.findAllByRole('button', { name: 'PDF report' }))[0])
  expect(await screen.findByRole('alert')).toHaveTextContent('Disk full')
})

test('the state map explains each kind of dot and plans a constituency', async () => {
  const square = { type: 'Polygon', coordinates: [[[80, 16], [81, 16], [81, 17], [80, 16]]] }
  const area = (id, name, more) => ({ id, name, electors: 1000, boundary: square, stations: 2, sites: 1, stand_ins: 0, zones: 1, ...more })
  api.pollingMap.mockResolvedValue({
    state: 'Andhra Pradesh', electors: 3000, stations: 5, roll_date: '2026-12-22', positions_year: 2017, max_per_station: 1200, voters_per_station: 751,
    constituencies_total: 2, constituencies: [{ number: 80, name: 'Central', stations: 2, sites: 1, district_id: 1 }],
    districts: [area(1, 'North'), area(2, 'South', { stations: 0, sites: 0, stand_ins: 1 })],
    sites: [[11, 16.1, 80.1, 1, 2], [12, 16.2, 80.2, 2, 0]], zones: [[21, 16.1, 80.1, 1, 'Rampur', 2, 1], [22, 16.2, 80.2, 2, 'Sitapur', 0, 1]],
  })
  api.pollingSite.mockImplementation(async (id) => (id === 11
    ? { id, district: 'North', place: 'Rampur', constituency_number: 80, constituency: 'Central', stations: [{ number: '1', name: 'School, east' }, { number: '2', name: 'School, west' }] }
    : { id, district: 'South', place: 'Sitapur', constituency_number: null, constituency: null, stations: [] }))
  api.elections.mockResolvedValue([{ id: 4, name: 'General', polling_date: '2027-04-18' }])
  api.planConstituency.mockResolvedValue({ id: 9 })
  renderPage(<Geography />)

  await userEvent.click(await screen.findByRole('button', { name: 'site 11' }))
  expect(await screen.findByText('2 polling stations')).toBeInTheDocument()
  expect(screen.getByText('Election Commission, 2017')).toBeInTheDocument()
  expect(screen.getByText('about 1,502 (estimate)')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'site 12' }))
  expect(await screen.findByText(/No official station position/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'zone 22' }))
  expect(await screen.findByText('Not known')).toBeInTheDocument()

  await userEvent.selectOptions(screen.getByLabelText('Show'), 'South')
  expect(screen.queryByRole('button', { name: 'site 11' })).not.toBeInTheDocument()
  expect(screen.queryByText('Not known')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Show all districts' }))

  await userEvent.click(screen.getByRole('button', { name: 'Create scenario' }))
  expect(api.planConstituency).not.toHaveBeenCalled()
  await userEvent.selectOptions(screen.getByLabelText('Constituency'), '80')
  await userEvent.selectOptions(screen.getByLabelText('Election'), 'General')
  await userEvent.click(screen.getByRole('button', { name: 'Create scenario' }))
  await waitFor(() => expect(api.planConstituency).toHaveBeenCalledWith('Andhra Pradesh', '80', { election_id: 4, name: 'Central, real stations' }))
})

test('a real district is selected before the synthetic samples', async () => {
  const sample = { ...scenario, district: { ...scenario.district, is_synthetic: true } }
  api.scenarios.mockResolvedValue([sample, { ...sample, id: 2, name: 'Real', district: { id: 2, name: 'NTR', state: 'Andhra Pradesh', is_synthetic: false } }])
  api.login.mockResolvedValue({ access_token: 't', user: { id: 1, full_name: 'P', role: 'planner' } })
  localStorage.setItem('qelms.scenario', '1')
  renderApp('/login')
  await userEvent.click(await screen.findByRole('radio', { name: 'Planner' }))
  await userEvent.type(screen.getByLabelText('Username or email'), 'planner')
  await userEvent.type(screen.getByLabelText('Password'), 'secret')
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByLabelText('Scenario')).toHaveDisplayValue('Real')
})
