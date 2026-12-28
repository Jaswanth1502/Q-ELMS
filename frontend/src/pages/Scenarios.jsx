import { Archive, ArchiveRestore, Copy, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { PageHeader } from '../components/layout/PageHeader'
import { Button, IconButton } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmModal, FormModal } from '../components/ui/Dialog'
import { EmptyState, ErrorState, Notice } from '../components/ui/Feedback'
import { SelectField, TextField } from '../components/ui/Field'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { useScenario } from '../state/scenario'
import { date, integer } from '../utils/format'
import { chosen, text } from '../utils/validation'

const NEW = 'new'

function CreateScenario({ onClose, onDone }) {
  const elections = useApi(['elections'], api.elections)
  const districts = useApi(['districts'], api.districts)
  const { act, busy } = useAction()
  const form = useForm(
    { name: '', description: '', election_id: '', district_id: '', election_name: '', election_type: 'General', polling_date: '' },
    (v) => ({
      name: text(v.name),
      election_id: chosen(v.election_id),
      district_id: chosen(v.district_id),
      ...(v.election_id === NEW && { election_name: text(v.election_name), election_type: text(v.election_type), polling_date: chosen(v.polling_date) }),
    }),
  )
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (v) => form.set(name, v) })
  const submit = form.submit(async (v) => {
    const { ok, result } = await act(async () => {
      let electionId = Number(v.election_id)
      if (v.election_id === NEW) {
        const election = await api.createElection({ name: v.election_name, election_type: v.election_type, polling_date: v.polling_date })
        // If the scenario itself is rejected, a second attempt must not create the election again.
        elections.reload()
        form.set('election_id', String(election.id))
        electionId = election.id
      }
      return api.createScenario({ name: v.name, description: v.description, election_id: electionId, district_id: Number(v.district_id) })
    }, 'Scenario created. Add a dataset next.')
    if (ok) onDone(result)
  })
  const failed = elections.error ?? districts.error
  return (
    <FormModal title="Create scenario" submitLabel="Create scenario" busy={busy} onClose={onClose} onSubmit={submit}>
      {failed && <Notice tone="warning">{failed.message}</Notice>}
      <TextField label="Scenario name" {...field('name')} />
      <SelectField label="Election" placeholder="Choose an election" {...field('election_id')}
        options={[...(elections.data ?? []).map((e) => [e.id, `${e.name} (${date(e.polling_date)})`]), [NEW, 'Add a new election']]} />
      {form.values.election_id === NEW && (
        <div className="grid gap-3 rounded-md bg-workspace p-3 sm:grid-cols-2">
          <TextField label="Election name" className="sm:col-span-2" {...field('election_name')} />
          <TextField label="Type" {...field('election_type')} />
          <TextField label="Polling date" type="date" {...field('polling_date')} />
        </div>
      )}
      <SelectField label="District" placeholder="Choose a district" options={(districts.data ?? []).map((d) => [d.id, `${d.name}, ${d.state}`])} {...field('district_id')} />
      <TextField label="Description" multiline {...field('description')} />
    </FormModal>
  )
}

function EditScenario({ scenario, duplicate, onClose, onDone }) {
  const { act, busy } = useAction()
  const form = useForm({ name: duplicate ? `${scenario.name} copy` : scenario.name, description: scenario.description }, (v) => ({ name: text(v.name) }))
  const submit = form.submit(async (v) => {
    const { ok, result } = await act(
      () => (duplicate ? api.duplicateScenario(scenario.id, v.name) : api.updateScenario(scenario.id, v)),
      duplicate ? 'Scenario duplicated with its dataset, resources and configurations' : 'Scenario updated',
    )
    if (ok) onDone(result)
  })
  return (
    <FormModal title={duplicate ? 'Duplicate scenario' : 'Edit scenario'} submitLabel={duplicate ? 'Duplicate' : 'Save'} busy={busy} onClose={onClose} onSubmit={submit}>
      <TextField label="Scenario name" value={form.values.name} error={form.errors.name} onChange={(v) => form.set('name', v)} />
      {!duplicate && <TextField label="Description" multiline value={form.values.description} onChange={(v) => form.set('description', v)} />}
    </FormModal>
  )
}

export default function Scenarios() {
  const { canEdit } = useAuth()
  const { scenarios, scenario: selected, select, reload: reloadAll } = useScenario()
  const [filter, setFilter] = useState({ search: '', status: '', election_id: '' })
  const [dialog, setDialog] = useState(null)
  const { act, busy } = useAction()
  const params = Object.fromEntries(Object.entries(filter).filter(([, v]) => v))
  const list = useApi(['scenario-list', params], () => api.scenarios(params))
  const [shown, setShown] = useState(null)
  // Keep the previous rows on screen while a new filter loads.
  if (list.data && list.data !== shown) setShown(list.data)
  const elections = [...new Map(scenarios.map((s) => [s.election.id, s.election.name]))]
  const refresh = () => { list.reload(); reloadAll() }
  const close = () => setDialog(null)
  const done = (result) => { close(); refresh(); if (result?.id && dialog.kind !== 'edit') select(result.id) }
  const archive = async (s) => {
    const status = s.status === 'archived' ? 'active' : 'archived'
    if ((await act(() => api.updateScenario(s.id, { status }), status === 'archived' ? 'Scenario archived' : 'Scenario reactivated')).ok) refresh()
  }
  const activate = async (s) => (await act(() => api.updateScenario(s.id, { status: 'active' }), 'Scenario activated')).ok && refresh()
  const erase = async () => (await act(() => api.deleteScenario(dialog.scenario.id), 'Scenario deleted')).ok && done()

  const stop = (handler) => (e) => { e.stopPropagation(); handler() }
  return (
    <>
      <PageHeader title="Election Scenarios" description="Each scenario has its own dataset versions, resources, configurations and runs."
        actions={canEdit && <Button variant="primary" icon={Plus} onClick={() => setDialog({ kind: 'create' })}>Create scenario</Button>} />
      <Card padded={false}>
        <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-3">
          <TextField label="Search" type="search" placeholder="Scenario name" value={filter.search} onChange={(search) => setFilter({ ...filter, search })} />
          <SelectField label="Status" placeholder="All statuses" value={filter.status} onChange={(status) => setFilter({ ...filter, status })} options={[['draft', 'Draft'], ['active', 'Active'], ['archived', 'Archived']]} />
          <SelectField label="Election" placeholder="All elections" value={filter.election_id} onChange={(election_id) => setFilter({ ...filter, election_id })} options={elections} />
        </div>
        {list.error && !shown ? <ErrorState error={list.error} onRetry={list.reload} /> : shown?.length === 0 ? (
          <EmptyState title="No scenarios match">{Object.keys(params).length ? 'Change or clear the filters.' : 'Create the first scenario to begin.'}</EmptyState>
        ) : shown && (
          <DataTable caption="Scenarios" rows={shown} selectedKey={selected?.id} onRowClick={(s) => select(s.id)} columns={[
            { key: 'name', header: 'Scenario', render: (s) => <><p className="font-medium">{s.name}</p><p className="max-w-sm truncate text-muted">{s.description}</p></> },
            { key: 'district', header: 'District', sortable: false, render: (s) => s.district.name },
            { key: 'election', header: 'Polling date', sortable: false, render: (s) => <span className="whitespace-nowrap">{date(s.election.polling_date)}</span> },
            { key: 'status', header: 'Status', render: (s) => <StatusBadge status={s.status} /> },
            { key: 'dataset_version', header: 'Dataset', render: (s) => s.dataset_version ? <span className="flex items-center gap-1.5 whitespace-nowrap">v{s.dataset_version}<StatusBadge status={s.validation_status} /></span> : <span className="text-muted">None</span> },
            { key: 'voters', header: 'Voters', numeric: true, render: (s) => integer(s.voters) },
            { key: 'runs', header: 'Runs', numeric: true },
            ...(canEdit ? [{ key: 'id', header: <span className="sr-only">Actions</span>, sortable: false, render: (s) => (
              <div className="flex items-center justify-end">
                {s.status === 'draft' && <Button size="sm" variant="quiet" disabled={busy} onClick={stop(() => activate(s))}>Activate</Button>}
                <IconButton icon={Pencil} label={`Edit ${s.name}`} disabled={s.status === 'archived'} onClick={stop(() => setDialog({ kind: 'edit', scenario: s }))} />
                <IconButton icon={Copy} label={`Duplicate ${s.name}`} onClick={stop(() => setDialog({ kind: 'duplicate', scenario: s }))} />
                <IconButton icon={s.status === 'archived' ? ArchiveRestore : Archive} label={`${s.status === 'archived' ? 'Reactivate' : 'Archive'} ${s.name}`} disabled={busy} onClick={stop(() => archive(s))} />
                <IconButton icon={Trash2} label={`Delete ${s.name}`} onClick={stop(() => setDialog({ kind: 'delete', scenario: s }))} />
              </div>
            ) }] : []),
          ]} />
        )}
        <p className="border-t border-line px-4 py-2 text-[12px] text-muted">Select a row to work on that scenario.</p>
      </Card>
      {dialog?.kind === 'create' && <CreateScenario onClose={close} onDone={done} />}
      {(dialog?.kind === 'edit' || dialog?.kind === 'duplicate') && <EditScenario scenario={dialog.scenario} duplicate={dialog.kind === 'duplicate'} onClose={close} onDone={done} />}
      {dialog?.kind === 'delete' && (
        <ConfirmModal title="Delete scenario" confirmLabel="Delete permanently" busy={busy} onConfirm={erase} onClose={close}>
          This deletes “{dialog.scenario.name}” with all its datasets, resources, {dialog.scenario.runs} runs and report records. It cannot be undone.
        </ConfirmModal>
      )}
    </>
  )
}
