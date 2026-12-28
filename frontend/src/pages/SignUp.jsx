import { Link } from 'react-router-dom'
import { AccountPage } from '../components/layout/AccountPage'
import { Button } from '../components/ui/Button'
import { Notice } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { RoleField } from '../components/ui/RoleField'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { useSubmit } from '../hooks/useSubmit'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { text, username } from '../utils/validation'

export default function SignUp() {
  const { signup } = useAuth()
  const status = useApi(['signup'], api.signupStatus)
  const form = useForm({ requested_role: 'viewer', full_name: '', username: '', password: '', repeat: '' }, (v) => ({
    full_name: text(v.full_name),
    username: username(v.username),
    password: text(v.password, 10, 200),
    repeat: v.repeat === v.password ? undefined : 'The passwords are not the same',
  }))
  const { send, failure, busy } = useSubmit((v) => signup({ requested_role: v.requested_role, full_name: v.full_name, username: v.username, password: v.password }))
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (value) => form.set(name, value) })
  return (
    <AccountPage title="Create an account" description="Choose the role you need and set up your account."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-primary hover:underline">Sign in</Link></>}>
      {status.data?.enabled === false ? (
        <Notice title="Sign-up is switched off">Ask an administrator of this installation for an account.</Notice>
      ) : (
        <form onSubmit={form.submit(send)} noValidate className="flex flex-col gap-4">
          {failure && <div role="alert"><Notice tone="warning">{failure}</Notice></div>}
          <RoleField label="Role" value={form.values.requested_role} onChange={(v) => form.set('requested_role', v)}
            note={(role) => role.key !== 'viewer' && 'An administrator must approve this role. You start as a viewer.'} />
          <TextField label="Full name" autoComplete="name" {...field('full_name')} />
          <TextField label="Username" autoComplete="username" autoCapitalize="none" hint="Lowercase letters, digits, dots and dashes" {...field('username')} />
          <TextField label="Password" type="password" autoComplete="new-password" hint="At least 10 characters" {...field('password')} />
          <TextField label="Repeat password" type="password" autoComplete="new-password" {...field('repeat')} />
          <Button type="submit" variant="primary" busy={busy}>Sign up</Button>
        </form>
      )}
    </AccountPage>
  )
}
