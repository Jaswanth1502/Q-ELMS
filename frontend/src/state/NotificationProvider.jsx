import { CircleCheck, TriangleAlert, X } from 'lucide-react'
import { useCallback, useMemo, useRef, useState } from 'react'
import { NotificationContext } from './notifications'

export function NotificationProvider({ children }) {
  const [items, setItems] = useState([])
  const next = useRef(0)
  const dismiss = useCallback((id) => setItems((old) => old.filter((n) => n.id !== id)), [])
  const notify = useMemo(() => {
    const add = (kind, message, lines = []) => {
      const id = ++next.current
      setItems((old) => [...old.slice(-3), { id, kind, message, lines }])
      setTimeout(() => dismiss(id), kind === 'error' ? 9000 : 4500)
    }
    return { success: (message) => add('success', message), error: (message, lines) => add('error', message, lines) }
  }, [dismiss])

  return (
    <NotificationContext value={notify}>
      {children}
      {/* A manual popover would be needed to sit above an open dialog; dialogs close before success. */}
      <div className="fixed right-4 bottom-4 z-50 flex w-88 max-w-[calc(100vw-2rem)] flex-col gap-2" aria-live="polite">
        {items.map(({ id, kind, message, lines }) => (
          <div key={id} role={kind === 'error' ? 'alert' : 'status'}
            className={`card flex gap-2.5 border-l-4 p-3 shadow-sm ${kind === 'error' ? 'border-l-amber' : 'border-l-success'}`}>
            {kind === 'error'
              ? <TriangleAlert size={17} className="mt-px shrink-0 text-amber" aria-hidden />
              : <CircleCheck size={17} className="mt-px shrink-0 text-success" aria-hidden />}
            <div className="min-w-0 flex-1">
              <p>{message}</p>
              {lines.map((line) => <p key={line} className="mt-1 text-[12px] text-muted">{line}</p>)}
            </div>
            <button type="button" onClick={() => dismiss(id)} aria-label="Dismiss" className="self-start text-muted"><X size={15} /></button>
          </div>
        ))}
      </div>
    </NotificationContext>
  )
}
