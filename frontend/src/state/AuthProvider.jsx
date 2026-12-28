import { useEffect, useMemo, useState } from 'react'
import { api } from '../services/api'
import { session } from '../services/http'
import { AuthContext } from './auth'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(() => Boolean(session.token))
  const [expired, setExpired] = useState(false)

  useEffect(() => {
    session.onExpired = () => {
      setUser(null)
      setExpired(true)
    }
    if (session.token) {
      api.me().then(setUser, () => setUser(null)).finally(() => setChecking(false))
    }
  }, [])

  const value = useMemo(
    () => ({
      user,
      checking,
      expired,
      canEdit: user?.role === 'admin' || user?.role === 'planner',
      isAdmin: user?.role === 'admin',
      login: async (username, password) => {
        const response = await api.login({ username, password })
        session.save(response.access_token)
        setExpired(false)
        setUser(response.user)
      },
      logout: () => {
        session.clear()
        setExpired(false)
        setUser(null)
      },
    }),
    [user, checking, expired],
  )
  return <AuthContext value={value}>{children}</AuthContext>
}
