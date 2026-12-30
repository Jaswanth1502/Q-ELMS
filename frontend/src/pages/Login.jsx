import { Link } from 'react-router-dom'
import { AccountPage } from '../components/layout/AccountPage'
import { Button } from '../components/ui/Button'
import { Notice } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { RoleField } from '../components/ui/RoleField'
import { useForm } from '../hooks/useForm'
import { useSubmit } from '../hooks/useSubmit'
import { useAuth } from '../state/auth'
import { text } from '../utils/validation'

export default function Login() {
  const { login, expired } = useAuth()
  const form = useForm({ role: '', username: '', password: '' }, (v) => ({ role: v.role ? undefined : 'Choose your role', username: text(v.username, 1), password: text(v.password, 1, 200) }))
  const { send, failure, busy } = useSubmit((v) => login(v))
  return (
    <AccountPage title="Sign in" description="Choose your role, then enter your account."
      footer={<>No account yet? <Link to="/signup" className="font-medium text-primary hover:underline">Create a viewer account</Link></>}>
      <form onSubmit={form.submit(send)} noValidate className="flex flex-col gap-4">
        {failure ? <div role="alert"><Notice tone="warning">{failure}</Notice></div> : expired && <Notice>Your session has ended. Sign in again.</Notice>}
        <RoleField label="Role" value={form.values.role} error={form.errors.role} onChange={(v) => form.set('role', v)} />
        <TextField label="Username or email" autoComplete="username" autoCapitalize="none" value={form.values.username} error={form.errors.username} onChange={(v) => form.set('username', v)} />
        <TextField label="Password" type="password" autoComplete="current-password" value={form.values.password} error={form.errors.password} onChange={(v) => form.set('password', v)} />
        <Button type="submit" variant="primary" busy={busy}>Sign in</Button>
      </form>
    </AccountPage>
  )
}
