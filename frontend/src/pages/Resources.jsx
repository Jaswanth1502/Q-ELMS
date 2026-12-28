import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { NeedsData, PageHeader } from '../components/layout/PageHeader'
import { Button, IconButton } from '../components/ui/Button'
import { Card, Meter, MetricCard } from '../components/ui/Card'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmModal, FormModal } from '../components/ui/Dialog'
import { EmptyState, Loadable, Notice } from '../components/ui/Feedback'
import { NumberField, TextField } from '../components/ui/Field'
import { Tabs } from '../components/ui/Tabs'
import { useAction } from '../hooks/useAction'
import { useApi } from '../hooks/useApi'
import { useForm } from '../hooks/useForm'
import { api } from '../services/api'
import { useAuth } from '../state/auth'
import { useScenario } from '../state/scenario'
import { integer, percent, RESOURCES, rupees } from '../utils/format'
import { number, text } from '../utils/validation'

const COUNT = { min: 0, max: 1_000_000, integer: true }

function InventoryModal({ scenario, kind, row, onClose, onDone }) {
  const { act, busy } = useAction()
  const form = useForm(row ?? { category: '', total_units: '', unavailable_units: 0, unit_cost: '' }, (v) => ({
    category: text(v.category, 2, 80),
    total_units: number(v.total_units, COUNT),
    unavailable_units: number(v.unavailable_units, COUNT) ?? (Number(v.unavailable_units) > Number(v.total_units) ? 'Cannot exceed the total' : undefined),
    unit_cost: number(v.unit_cost, { min: 0 }),
  }))
  const submit = form.submit(async (v) => {
    const body = { category: v.category, total_units: Number(v.total_units), unavailable_units: Number(v.unavailable_units), unit_cost: Number(v.unit_cost) }
    const request = () => (row ? api.updateInventory(scenario.id, kind, row.id, body) : api.addInventory(scenario.id, kind, body))
    if ((await act(request, 'Inventory saved')).ok) onDone()
  })
  const field = (name) => ({ value: form.values[name], error: form.errors[name], onChange: (v) => form.set(name, v) })
  return (
    <FormModal title={`${row ? 'Edit' : 'Add'} category: ${RESOURCES[kind]}`} busy={busy} onClose={onClose} onSubmit={submit}>
      <TextField label="Category" {...field('category')} />
      <div className="grid gap-3 sm:grid-cols-3">
        <NumberField label="Total units" {...field('total_units')} />
        <NumberField label="Unavailable units" {...field('unavailable_units')} />
        <NumberField label="Cost per unit (₹)" {...field('unit_cost')} />
      </div>
    </FormModal>
  )
}

const NORMS = [
  ['min_per_station', 'Minimum per station', { min: 0, max: 1000, integer: true }],
  ['voters_per_unit', 'Voters served per unit', { min: 1, max: 100_000, integer: true }],
  ['max_per_station', 'Maximum per station', { min: 1, max: 1000, integer: true }],
  ['high_risk_extra', 'Extra at high-risk sites', { min: 0, max: 1000, integer: true }],
]

function NormForm({ scenario, resource, writable, onDone }) {
  const { act, busy } = useAction()
  const form = useForm(resource.norm ?? {}, (v) => {
    const errors = Object.fromEntries(NORMS.map(([key, , rule]) => [key, number(v[key], rule)]))
    if (!errors.max_per_station && Number(v.max_per_station) < Number(v.min_per_station) + Number(v.high_risk_extra)) {
      errors.max_per_station = 'Must cover the minimum plus the high-risk extra'
    }
    return errors
  })
  const submit = form.submit(async (v) => {
    const body = Object.fromEntries(NORMS.map(([key]) => [key, Number(v[key])]))
    if ((await act(() => api.setNorm(scenario.id, resource.resource, body), 'Norms saved. New runs will use them.')).ok) onDone()
  })
  return (
    <form onSubmit={submit} noValidate>
      <fieldset disabled={!writable} className="flex flex-col gap-3">
        <div className="grid gap-3 sm:grid-cols-2">
          {NORMS.map(([key, label]) => <NumberField key={key} label={label} value={form.values[key]} error={form.errors[key]} onChange={(v) => form.set(key, v)} />)}
        </div>
        {writable && <Button type="submit" variant="primary" busy={busy} className="self-start">Save norms</Button>}
      </fieldset>
    </form>
  )
}

export default function Resources() {
  const { canEdit } = useAuth()
  const { scenario } = useScenario()
  const [kind, setKind] = useState('staff')
  const [dialog, setDialog] = useState(null)
  const { act, busy } = useAction()
  const resources = useApi(scenario && ['resources', scenario.id], () => api.resources(scenario.id))
  const board = useApi(scenario && ['dashboard', scenario.id], () => api.dashboard(scenario.id))
  if (!scenario?.dataset_id) return <><PageHeader title="Resource Management" /><NeedsData scenario={scenario} /></>
  const writable = canEdit && scenario.status !== 'archived'
  const done = () => { setDialog(null); resources.reload() }

  return (
    <>
      <PageHeader title="Resource Management" description="Supplies and norms of this scenario. Runs already made keep the values they were started with." />
      <Loadable request={resources} rows={8}>
        {(items) => {
          const resource = items.find((r) => r.resource === kind)
          const use = board.data?.resource_use.find((r) => r.resource === kind)
          const short = items.filter((r) => r.available < r.minimum_needed)
          return (
            <>
              {short.length > 0 && <Notice tone="warning" title="Supply is too low for any plan">{short.map((r) => `${RESOURCES[r.resource]}: ${integer(r.available)} usable, at least ${integer(r.minimum_needed)} needed`).join('. ')}</Notice>}
              <div className="grid gap-3 md:grid-cols-3">
                {items.map((r) => <MetricCard key={r.resource} label={RESOURCES[r.resource]} value={integer(r.available)} note={`usable of ${integer(r.total)}, at least ${integer(r.minimum_needed)} needed`} />)}
              </div>
              <Card padded={false}>
                <Tabs label="Resource" value={kind} onChange={setKind} tabs={items.map((r) => [r.resource, RESOURCES[r.resource]])} />
              </Card>
              <div className="grid items-start gap-4 xl:grid-cols-5">
                <Card title="Inventory" padded={false} className="xl:col-span-3" note={`Mean cost ${rupees(resource.unit_cost)} per usable unit`}
                  actions={writable && <Button size="sm" icon={Plus} onClick={() => setDialog({ kind: 'edit' })}>Add category</Button>}>
                  {resource.inventory.length === 0 ? <EmptyState title="No inventory">Add a category to supply this resource.</EmptyState> : (
                    <DataTable key={kind} caption="Inventory" rows={resource.inventory} columns={[
                      { key: 'category', header: 'Category' },
                      { key: 'total_units', header: 'Total', numeric: true, render: (r) => integer(r.total_units) },
                      { key: 'unavailable_units', header: 'Unavailable', numeric: true, render: (r) => integer(r.unavailable_units) },
                      { key: 'available_units', header: 'Usable', numeric: true, render: (r) => integer(r.available_units) },
                      { key: 'unit_cost', header: 'Unit cost', numeric: true, render: (r) => rupees(r.unit_cost) },
                      ...(writable ? [{ key: 'id', header: <span className="sr-only">Actions</span>, sortable: false, render: (r) => (
                        <div className="flex justify-end">
                          <IconButton icon={Pencil} label={`Edit ${r.category}`} onClick={() => setDialog({ kind: 'edit', row: r })} />
                          <IconButton icon={Trash2} label={`Delete ${r.category}`} onClick={() => setDialog({ kind: 'delete', row: r })} />
                        </div>
                      ) }] : []),
                    ]} />
                  )}
                </Card>
                <div className="flex flex-col gap-4 xl:col-span-2">
                  <Card title="Station norms" note="Units a station needs, from its voters and risk level">
                    <NormForm key={`${scenario.id}${kind}`} scenario={scenario} resource={resource} writable={writable} onDone={done} />
                  </Card>
                  <Card title="Use in the lowest-cost plan" note={board.data?.best_run ? `Run ${board.data.best_run.id}` : undefined}>
                    {use ? <Meter label={RESOURCES[kind]} value={use.used} max={use.available} text={`${integer(use.used)} / ${integer(use.available)} (${percent(use.used / use.available, 0)})`} />
                      : <p className="text-muted">Shown once a feasible plan exists.</p>}
                  </Card>
                </div>
              </div>
            </>
          )
        }}
      </Loadable>
      {dialog?.kind === 'edit' && <InventoryModal scenario={scenario} kind={kind} row={dialog.row} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === 'delete' && (
        <ConfirmModal title="Delete category" confirmLabel="Delete" busy={busy} onClose={() => setDialog(null)}
          onConfirm={async () => (await act(() => api.deleteInventory(scenario.id, kind, dialog.row.id), 'Category deleted')).ok && done()}>
          “{dialog.row.category}” with {integer(dialog.row.total_units)} units will be removed from this scenario.
        </ConfirmModal>
      )}
    </>
  )
}
