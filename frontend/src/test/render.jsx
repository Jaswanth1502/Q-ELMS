import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AuthContext } from '../state/auth'
import { NotificationProvider } from '../state/NotificationProvider'
import { ScenarioContext } from '../state/scenario'

export const scenario = {
  id: 1, name: 'Pilot', description: '', status: 'active', dataset_id: 5, dataset_version: 1, validation_status: 'valid',
  zones: 10, candidates: 5, voters: 9000, runs: 0,
  election: { id: 1, name: 'General', polling_date: '2027-04-18' }, district: { id: 1, name: 'Test district', state: 'Test' },
}

export function renderPage(page, { role = 'planner', selected = scenario, path = '/' } = {}) {
  const auth = { user: { id: 1, full_name: 'Test User', role }, canEdit: role !== 'viewer', isAdmin: role === 'admin' }
  const state = { scenarios: selected ? [selected] : [], scenario: selected, select: () => {}, reload: () => {} }
  return render(
    <MemoryRouter initialEntries={[path]}><NotificationProvider><AuthContext value={auth}><ScenarioContext value={state}>{page}</ScenarioContext></AuthContext></NotificationProvider></MemoryRouter>,
  )
}
