import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi } from 'vitest'
import { DataTable } from '../components/ui/DataTable'
import { Modal } from '../components/ui/Dialog'
import { Loadable } from '../components/ui/Feedback'
import { TextField } from '../components/ui/Field'
import { StatusBadge } from '../components/ui/StatusBadge'
import { useApi } from '../hooks/useApi'
import { toApiError } from '../services/http'
import { cheapestPlan, percent, rupees, seconds, signedPercent } from '../utils/format'
import { number, text } from '../utils/validation'

const rows = Array.from({ length: 15 }, (_, n) => ({ id: n + 1, name: `Row ${n + 1}`, value: n === 3 ? null : (n * 7) % 15 }))
const columns = [{ key: 'name', header: 'Name' }, { key: 'value', header: 'Value', numeric: true }]
const firstCells = () => screen.getAllByRole('row').slice(1).map((r) => within(r).getAllByRole('cell')[1].textContent)

test('DataTable pages and sorts, keeping missing values last', async () => {
  render(<DataTable columns={columns} rows={rows} pageSize={10} />)
  expect(screen.getAllByRole('row')).toHaveLength(11)
  await userEvent.click(screen.getByRole('button', { name: 'Value' }))
  expect(firstCells().map(Number)).toEqual([0, 1, 2, 3, 4, 5, 7, 8, 9, 10])
  await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
  expect(firstCells().at(-1)).toBe('')
  expect(screen.getByRole('columnheader', { name: 'Value' })).toHaveAttribute('aria-sort', 'ascending')
})

test('DataTable rows can be chosen with the keyboard', async () => {
  const choose = vi.fn()
  render(<DataTable columns={columns} rows={rows.slice(0, 2)} onRowClick={choose} />)
  screen.getAllByRole('row')[1].focus()
  await userEvent.keyboard('{Enter}')
  expect(choose).toHaveBeenCalledWith(rows[0])
})

test('fields connect their label and error', () => {
  render(<TextField label="Name" error="Required" value="" onChange={() => {}} />)
  expect(screen.getByLabelText('Name')).toBeInvalid()
  expect(screen.getByLabelText('Name')).toHaveAccessibleDescription(/Required/)
})

test('status is written, not only coloured', () => {
  render(<StatusBadge status="infeasible" />)
  expect(screen.getByText('Infeasible')).toBeInTheDocument()
})

test('a modal closes from its close button', async () => {
  const close = vi.fn()
  render(<Modal title="Edit" onClose={close}>Body</Modal>)
  await userEvent.click(screen.getByRole('button', { name: 'Close' }))
  expect(close).toHaveBeenCalledOnce()
})

function Probe({ id, load, interval }) {
  const request = useApi(id && ['x', id], () => load(id), { interval })
  return <Loadable request={request} empty={<p>Empty</p>}>{(d) => <p>{d.join()}</p>}</Loadable>
}

test('requests move through loading, error, retry, empty and data', async () => {
  const load = vi.fn().mockRejectedValueOnce(new Error('Offline')).mockResolvedValueOnce([]).mockResolvedValue(['done'])
  const { rerender } = render(<Probe id={1} load={load} />)
  expect(screen.getByRole('status', { name: 'Loading' })).toBeInTheDocument()
  expect(await screen.findByText('Offline')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('Empty')).toBeInTheDocument()
  rerender(<Probe id={2} load={load} />)
  expect(await screen.findByText('done')).toBeInTheDocument()
})

test('a slow answer for an old key is ignored', async () => {
  const resolve = {}
  const load = (id) => new Promise((r) => { resolve[id] = r })
  const { rerender } = render(<Probe id={1} load={load} />)
  rerender(<Probe id={2} load={load} />)
  await act(async () => resolve[2](['new']))
  await act(async () => resolve[1](['old']))
  expect(screen.getByText('new')).toBeInTheDocument()
})

test('polling stops when the interval says so', async () => {
  const load = vi.fn().mockResolvedValueOnce(['running']).mockResolvedValue(['finished'])
  render(<Probe id={1} load={load} interval={(d) => (d?.[0] === 'running' ? 10 : null)} />)
  await screen.findByText('finished')
  await new Promise((r) => setTimeout(r, 60))
  await waitFor(() => expect(load).toHaveBeenCalledTimes(2))
})

test('server errors keep their message, including inside downloads', async () => {
  const data = { error: { message: 'No plan', details: ['a'] } }
  expect(await toApiError({ response: { status: 409, data } })).toMatchObject({ message: 'No plan', status: 409, details: ['a'] })
  const blob = { text: async () => JSON.stringify(data) }
  Object.setPrototypeOf(blob, Blob.prototype)
  expect((await toApiError({ response: { status: 409, data: blob } })).message).toBe('No plan')
  expect((await toApiError({})).message).toMatch(/cannot be reached/)
})

test('formatting and validation helpers', () => {
  expect(rupees(1234567.4)).toBe('₹12,34,567')
  expect(rupees(null)).toBe('–')
  expect(percent(0.1234)).toBe('12.3%')
  expect(signedPercent(0.0371)).toBe('+3.71%')
  expect(seconds(90)).toBe('1.5 min')
  expect(number('', {})).toBe('Enter a number')
  expect(number('2.5', { integer: true })).toBe('Enter a whole number')
  expect(number(0, { min: 0 })).toBeUndefined()
  expect(text(' ')).toBe('Required')
  const part = { scope: 'subproblem', objective_total: 1 }
  const full = { scope: 'full', objective_total: 9 }
  expect(cheapestPlan([part, { scope: 'full', objective_total: 10 }, full])).toBe(full)
})
