import { api } from '../services/api'
import { isActive } from '../utils/format'
import { useApi } from './useApi'

/** Runs of a scenario, refreshed quickly while any of them is queued or running. */
export const useRuns = (scenario) =>
  useApi(scenario && ['runs', scenario.id], () => api.runs({ scenario_id: scenario.id, limit: 200 }), {
    interval: (data) => (data?.items.some(isActive) ? 1500 : null),
  })
