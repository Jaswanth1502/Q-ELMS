import { Link } from 'react-router-dom'
import { AccountPage } from '../components/layout/AccountPage'
import { Button } from '../components/ui/Button'
import { Notice } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { useForm } from '../hooks/useForm'
import { useSubmit } from '../hooks/useSubmit'
import { useAuth } from '../state/auth'
import { text } from '../utils/validation'

export default function Login() {
  const { login, expired } = useAuth()
  const form = useForm({ username: '', password: '' }, (v) => ({ username: text(v.username, 1), password: text(v.password, 1, 200) }))
  const { send, failure, busy } = useSubmit((v) => login(v.username, v.password))
  return (
    <AccountPage title="Sign in" description="Open your scenarios, plans and reports."
      footer={<>No account yet? <Link to="/signup" className="font-medium text-primary hover:underline">Sign up</Link></>}>
      <form onSubmit={form.submit(send)} noValidate className="flex flex-col gap-4">
        {failure ? <div role="alert"><Notice tone="warning">{failure}</Notice></div> : expired && <Notice>Your session has ended. Sign in again.</Notice>}
        <TextField label="Username" autoComplete="username" autoCapitalize="none" autoFocus value={form.values.username} error={form.errors.username} onChange={(v) => form.set('username', v)} />
        <TextField label="Password" type="password" autoComplete="current-password" value={form.values.password} error={form.errors.password} onChange={(v) => form.set('password', v)} />
        <Button type="submit" variant="primary" busy={busy}>Sign in</Button>
      </form>
    </AccountPage>
  )
}
