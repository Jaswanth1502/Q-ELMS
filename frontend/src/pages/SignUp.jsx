import { Link } from 'react-router-dom'
import { AccountPage } from '../components/layout/AccountPage'
import { Button } from '../components/ui/Button'
import { Notice } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { useSubmit } from '../hooks/useSubmit'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { text, username } from '../utils/validation'

export default function SignUp() {
  const { signup } = useAuth()
  const status = useApi(['signup'], api.signupStatus)
  const form = useForm({ full_name: '', username: '', password: '', repeat: '' }, (v) => ({
    full_name: text(v.full_name),
    username: username(v.username),
    password: text(v.password, 10, 200),
    repeat: v.repeat === v.password ? undefined : 'The passwords are not the same',
  }))
  const { send, failure, busy } = useSubmit((v) => signup({ full_name: v.full_name, username: v.username, password: v.password }))
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (value) => form.set(name, value) })
  return (
    <AccountPage title="Create a viewer account" description="Viewers read every page and download reports. Planner and administrator accounts are added by an administrator."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-primary hover:underline">Sign in</Link></>}>
      {status.data?.enabled === false ? (
        <Notice title="Sign-up is switched off">Ask an administrator of this installation for an account.</Notice>
      ) : (
        <form onSubmit={form.submit(send)} noValidate className="flex flex-col gap-4">
          {failure && <div role="alert"><Notice tone="warning">{failure}</Notice></div>}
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
