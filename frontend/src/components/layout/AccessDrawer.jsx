import { useState } from 'react'
import { useAction } from '../../hooks/useAction'
import { useApi } from '../../hooks/useApi'
import { useForm } from '../../hooks/useForm'
import { api } from '../../services/api'
import { useAuth } from '../../state/auth'
import { dateTime, title } from '../../utils/format'
import { ROLES, roleLabel } from '../../utils/roles'
import { text, username } from '../../utils/validation'
import { Button } from '../ui/Button'
import { DataTable } from '../ui/DataTable'
import { Drawer } from '../ui/Dialog'
import { Loadable, Notice } from '../ui/Feedback'
import { SelectField, TextField } from '../ui/Field'
import { StatusBadge } from '../ui/StatusBadge'
import { Tabs } from '../ui/Tabs'

const OPTIONS = ROLES.map((r) => [r.key, r.label])
const BLANK = { username: '', full_name: '', password: '', role: 'viewer' }

function Users() {
  const { user: me } = useAuth()
  const users = useApi(['users'], api.users)
  const { act, busy } = useAction()
  const form = useForm(BLANK, (v) => ({
    username: username(v.username),
    full_name: text(v.full_name),
    password: text(v.password, 10, 200),
  }))
  const create = form.submit(async (values) => {
    if ((await act(() => api.createUser(values), 'Account created')).ok) {
      form.reset(BLANK)
      users.reload()
    }
  })
  const update = async (id, body) => (await act(() => api.updateUser(id, body), 'Account updated')).ok && users.reload()
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (v) => form.set(name, v) })
  return (
    <div className="flex flex-col gap-4 pt-4">
      {users.data?.filter((u) => u.requested_role).map((u) => (
        <Notice key={u.id} title={`${u.full_name} (${u.username}) asks for ${roleLabel(u.requested_role).toLowerCase()} access`}>
          <span className="mt-2 flex gap-2">
            <Button size="sm" variant="primary" disabled={busy} aria-label={`Approve ${u.username}`} onClick={() => update(u.id, { role: u.requested_role })}>Approve</Button>
            <Button size="sm" disabled={busy} aria-label={`Decline ${u.username}`} onClick={() => update(u.id, { role: u.role })}>Decline</Button>
          </span>
        </Notice>
      ))}
      <Loadable request={users}>
        {(rows) => (
          <DataTable caption="Accounts" rows={rows} columns={[
            { key: 'username', header: 'Account', render: (u) => <><p className="font-medium">{u.full_name}</p><p className="text-muted">{u.username}</p></> },
            { key: 'role', header: 'Role', render: (u) => (
              <select aria-label={`Role of ${u.username}`} className="control h-7" value={u.role} disabled={u.id === me.id || busy} onChange={(e) => update(u.id, { role: e.target.value })}>
                {OPTIONS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            ) },
            { key: 'is_active', header: 'State', render: (u) => <StatusBadge status={u.is_active ? 'active' : 'archived'} label={u.is_active ? 'Active' : 'Disabled'} /> },
            { key: 'id', header: '', sortable: false, render: (u) => u.id !== me.id && (
              <Button size="sm" disabled={busy} onClick={() => update(u.id, { is_active: !u.is_active })}>{u.is_active ? 'Disable' : 'Enable'}</Button>
            ) },
          ]} />
        )}
      </Loadable>
      <form onSubmit={create} noValidate className="card grid gap-3 p-4 sm:grid-cols-2">
        <h3 className="font-semibold sm:col-span-2">Add an account</h3>
        <TextField label="Username or email" autoComplete="off" {...field('username')} />
        <TextField label="Full name" autoComplete="off" {...field('full_name')} />
        <TextField label="Password" type="password" autoComplete="new-password" hint="At least 10 characters" {...field('password')} />
        <SelectField label="Role" options={OPTIONS} {...field('role')} />
        <Button type="submit" variant="primary" busy={busy} className="justify-self-start">Add account</Button>
      </form>
    </div>
  )
}

function Audit() {
  const logs = useApi(['audit'], () => api.auditLogs({ limit: 200 }))
  return (
    <Loadable request={logs}>
      {({ items }) => (
        <DataTable caption="Audit log" pageSize={20} rows={items} columns={[
          { key: 'created_at', header: 'Time', render: (r) => dateTime(r.created_at) },
          { key: 'username', header: 'User', render: (r) => r.username ?? '–' },
          { key: 'action', header: 'Action', render: (r) => title(r.action.replace('.', ' ')) },
          { key: 'entity_id', header: 'Record', render: (r) => `${title(r.entity_type)} ${r.entity_id ?? ''}` },
        ]} />
      )}
    </Loadable>
  )
}

export function AccessDrawer({ onClose }) {
  const [tab, setTab] = useState('users')
  return (
    <Drawer title="Users and audit log" onClose={onClose}>
      <Tabs label="Administration" tabs={[['users', 'Accounts'], ['audit', 'Audit log']]} value={tab} onChange={setTab} />
      {tab === 'users' ? <Users /> : <Audit />}
    </Drawer>
  )
}
