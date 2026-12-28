import { useMemo, useState } from 'react'
import { useApi } from '../hooks/useApi'
import { api } from '../services/api'
import { ScenarioContext } from './scenario'

// Not 'qelms.scenario': browsers may remember a sample there from before real districts existed.
const KEY = 'qelms.selected-scenario'

/** The scenario chosen in the header. Every page works on this one. */
export function ScenarioProvider({ children }) {
  const { data, error, loading, reload } = useApi(['scenarios'], () => api.scenarios())
  const [selectedId, setSelectedId] = useState(() => Number(localStorage.getItem(KEY)) || null)
  const value = useMemo(() => {
    const scenarios = data ?? []
    const scenario =
      scenarios.find((s) => s.id === selectedId) ??
      // Real districts come before the synthetic samples.
      scenarios.find((s) => s.status === 'active' && s.district.is_synthetic === false) ??
      scenarios.find((s) => s.status === 'active') ??
      scenarios[0] ??
      null
    return {
      scenarios,
      scenario,
      error,
      loading,
      reload,
      select: (id) => {
        localStorage.setItem(KEY, String(id))
        setSelectedId(id)
      },
    }
  }, [data, error, loading, reload, selectedId])
  return <ScenarioContext value={value}>{children}</ScenarioContext>
}
