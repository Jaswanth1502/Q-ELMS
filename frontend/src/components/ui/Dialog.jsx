import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'
import { Button, IconButton } from './Button'

/** The native dialog element provides focus trapping, Escape and an inert background. */
function Dialog({ title, onClose, children, className }) {
  const ref = useRef(null)
  const heading = useId()
  useEffect(() => {
    const element = ref.current
    if (!element.open) element.showModal()
    return () => element.close()
  }, [])
  return (
    <dialog ref={ref} aria-labelledby={heading} className={`border-line bg-white p-0 text-ink ${className}`}
      onCancel={(e) => { e.preventDefault(); onClose() }}
      onMouseDown={(e) => e.target === ref.current && onClose()}>
      <div className="flex max-h-[inherit] flex-col">
        <header className="flex items-center justify-between gap-4 border-b border-line px-4 py-3">
          <h2 id={heading} className="text-[15px] font-semibold">{title}</h2>
          <IconButton icon={X} label="Close" onClick={onClose} />
        </header>
        <div className="overflow-y-auto p-4">{children}</div>
      </div>
    </dialog>
  )
}

export const Modal = ({ wide, ...props }) => (
  <Dialog {...props} className={`m-auto max-h-[88vh] w-full rounded-lg border ${wide ? 'max-w-3xl' : 'max-w-lg'}`} />
)

export const Drawer = (props) => (
  <Dialog {...props} className="mr-0 ml-auto h-dvh max-h-dvh w-full max-w-xl border-l" />
)

/** A form inside a modal, with its submit and cancel buttons. */
export function FormModal({ title, submitLabel = 'Save', busy, onClose, onSubmit, children, wide }) {
  return (
    <Modal title={title} onClose={onClose} wide={wide}>
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        {children}
        <div className="flex justify-end gap-2 border-t border-line pt-3">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary" busy={busy}>{submitLabel}</Button>
        </div>
      </form>
    </Modal>
  )
}

export function ConfirmModal({ title, children, confirmLabel, busy, onConfirm, onClose }) {
  return (
    <Modal title={title} onClose={onClose}>
      <p>{children}</p>
      <div className="mt-5 flex justify-end gap-2">
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="dark" busy={busy} onClick={onConfirm}>{confirmLabel}</Button>
      </div>
    </Modal>
  )
}
