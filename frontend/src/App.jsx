import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/layout/AppLayout'
import { Skeleton } from './components/ui/Feedback'
import { useAuth } from './state/auth'
import { ScenarioProvider } from './state/ScenarioProvider'

const Home = lazy(() => import('./pages/Home'))
const Login = lazy(() => import('./pages/Login'))
const SignUp = lazy(() => import('./pages/SignUp'))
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
  const { user, checking, expired } = useAuth()
  if (checking) return <Skeleton className="p-10" />
  if (!user) {
    return (
      <Suspense fallback={<Skeleton className="p-10" />}>
        <Routes>
          <Route index element={expired ? <Login /> : <Home />} />
          <Route path="home" element={<Home />} />
          <Route path="signup" element={<SignUp />} />
          {/* A link into the application asks for a sign-in and then opens the wanted page. */}
          <Route path="*" element={<Login />} />
        </Routes>
      </Suspense>
    )
  }
  return (
    <ScenarioProvider>
      <Routes>
        <Route path="home" element={<Suspense fallback={<Skeleton className="p-10" />}><Home /></Suspense>} />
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
