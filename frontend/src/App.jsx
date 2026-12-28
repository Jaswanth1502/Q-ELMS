import { lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/layout/AppLayout'
import { Skeleton } from './components/ui/Feedback'
import Login from './pages/Login'
import { useAuth } from './state/auth'
import { ScenarioProvider } from './state/ScenarioProvider'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Scenarios = lazy(() => import('./pages/Scenarios'))
const Datasets = lazy(() => import('./pages/Datasets'))
const Geography = lazy(() => import('./pages/Geography'))
const Resources = lazy(() => import('./pages/Resources'))
const Optimisation = lazy(() => import('./pages/Optimisation'))
const Quantum = lazy(() => import('./pages/Quantum'))
const Results = lazy(() => import('./pages/Results'))
const Reports = lazy(() => import('./pages/Reports'))

export default function App() {
  const { user, checking } = useAuth()
  if (checking) return <Skeleton className="p-10" />
  if (!user) return <Login />
  return (
    <ScenarioProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="scenarios" element={<Scenarios />} />
          <Route path="datasets" element={<Datasets />} />
          <Route path="geography" element={<Geography />} />
          <Route path="resources" element={<Resources />} />
          <Route path="optimisation" element={<Optimisation />} />
          <Route path="quantum" element={<Quantum />} />
          <Route path="results" element={<Results />} />
          <Route path="reports" element={<Reports />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </ScenarioProvider>
  )
}
