import { useState } from 'react'
import { Button } from '../components/ui/Button'
import { Notice } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { useForm } from '../hooks/useForm'
import { useAuth } from '../state/auth'
import { text } from '../utils/validation'

export default function Login() {
  const { login, expired } = useAuth()
  const [failure, setFailure] = useState(null)
  const [busy, setBusy] = useState(false)
  const form = useForm({ username: '', password: '' }, (v) => ({ username: text(v.username, 1), password: text(v.password, 1, 200) }))
  const submit = form.submit(async ({ username, password }) => {
    setBusy(true)
    setFailure(null)
    try {
      await login(username, password)
    } catch (error) {
      setFailure(error.message)
      setBusy(false)
    }
  })
  return (
    <main className="flex min-h-dvh items-center justify-center p-4">
      <div className="card w-full max-w-sm p-6">
        <img src="/favicon.svg" alt="" className="size-9" />
        <h1 className="mt-3 text-[18px] font-semibold">Q-ELMS</h1>
        <p className="text-muted">Quantum Election Logistics Management System</p>
        <form onSubmit={submit} noValidate className="mt-5 flex flex-col gap-4">
          {failure ? <div role="alert"><Notice tone="warning">{failure}</Notice></div> : expired && <Notice>Your session has ended. Sign in again.</Notice>}
          <TextField label="Username" autoComplete="username" autoFocus value={form.values.username} error={form.errors.username} onChange={(v) => form.set('username', v)} />
          <TextField label="Password" type="password" autoComplete="current-password" value={form.values.password} error={form.errors.password} onChange={(v) => form.set('password', v)} />
          <Button type="submit" variant="primary" busy={busy}>Sign in</Button>
        </form>
      </div>
    </main>
  )
}
