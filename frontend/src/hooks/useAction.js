import { useCallback, useState } from 'react'
import { useNotify } from '../state/notifications'

/** Runs a request, shows the outcome as a notification and exposes a busy flag. */
export function useAction() {
  const notify = useNotify()
  const [busy, setBusy] = useState(false)
  const act = useCallback(
    async (request, success) => {
      setBusy(true)
      try {
        const result = await request()
        if (success) notify.success(typeof success === 'function' ? success(result) : success)
        return { ok: true, result }
      } catch (error) {
        const lines = Array.isArray(error.details) ? error.details.filter((d) => typeof d === 'string') : []
        notify.error(error.message, lines.slice(0, 5))
        return { ok: false, error }
      } finally {
        setBusy(false)
      }
    },
    [notify],
  )
  return { act, busy }
}
