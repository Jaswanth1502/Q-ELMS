import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp } from 'lucide-react'
import { useState } from 'react'
import { IconButton } from './Button'

/**
 * columns: { key, header, render?, numeric?, sortable? }. Sorting uses the raw value of `key`.
 */
export function DataTable({ columns, rows, rowKey = (r) => r.id, pageSize = 12, onRowClick, selectedKey, caption }) {
  const [sort, setSort] = useState(null)
  const [page, setPage] = useState(0)
  let sorted = rows
  if (sort) {
    const direction = sort.descending ? -1 : 1
    sorted = [...rows].sort((a, b) => {
      const [x, y] = [a[sort.key], b[sort.key]]
      if (x === y) return 0
      if (x === null || x === undefined) return 1
      if (y === null || y === undefined) return -1
      return direction * (typeof x === 'string' ? x.localeCompare(y, undefined, { numeric: true }) : x - y)
    })
  }
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize))
  const current = Math.min(page, pages - 1)
  const visible = sorted.slice(current * pageSize, (current + 1) * pageSize)
  const toggle = (key) =>
    setSort((old) => (old?.key !== key ? { key, descending: false } : old.descending ? null : { key, descending: true }))

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[13px]">
          {caption && <caption className="sr-only">{caption}</caption>}
          <thead>
            <tr className="border-b border-line bg-workspace">
              {columns.map((c) => {
                const state = sort?.key === c.key ? (sort.descending ? 'descending' : 'ascending') : undefined
                return (
                  <th key={c.key} scope="col" aria-sort={state}
                    className={`px-3 py-2 text-[12px] font-medium whitespace-nowrap text-muted ${c.numeric ? 'text-right' : 'text-left'}`}>
                    {c.sortable === false ? c.header : (
                      <button type="button" onClick={() => toggle(c.key)} className="inline-flex items-center gap-0.5 hover:text-ink">
                        {c.header}
                        {state === 'ascending' && <ChevronUp size={12} aria-hidden />}
                        {state === 'descending' && <ChevronDown size={12} aria-hidden />}
                      </button>
                    )}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const key = rowKey(row)
              const selected = selectedKey !== undefined && selectedKey === key
              return (
                <tr key={key} aria-selected={onRowClick ? selected : undefined} tabIndex={onRowClick ? 0 : undefined}
                  onClick={onRowClick && (() => onRowClick(row))}
                  onKeyDown={onRowClick && ((e) => e.key === 'Enter' && e.target === e.currentTarget && onRowClick(row))}
                  className={`border-b border-line last:border-0 ${selected ? 'bg-pale-blue' : ''} ${onRowClick ? 'cursor-pointer hover:bg-workspace' : ''}`}>
                  {columns.map((c) => (
                    <td key={c.key} className={`px-3 py-2 ${c.numeric ? 'num text-right whitespace-nowrap' : ''}`}>
                      {c.render ? c.render(row) : row[c.key]}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="flex items-center justify-end gap-1 border-t border-line px-3 py-1.5 text-[12px] text-muted">
          <span className="mr-2">{current * pageSize + 1}–{Math.min(sorted.length, (current + 1) * pageSize)} of {sorted.length}</span>
          <IconButton icon={ChevronLeft} label="Previous page" disabled={current === 0} onClick={() => setPage(current - 1)} />
          <IconButton icon={ChevronRight} label="Next page" disabled={current === pages - 1} onClick={() => setPage(current + 1)} />
        </div>
      )}
    </div>
  )
}
