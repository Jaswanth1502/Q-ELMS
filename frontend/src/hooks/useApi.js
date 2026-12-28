import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Loads data for a key and reloads when the key changes.
 * A null key means "nothing to load". `interval` may be a function of the data and returns
 * milliseconds until the next refresh, or a falsy value to stop polling.
 */
export function useApi(key, load, { interval } = {}) {
  const [state, setState] = useState({ key: null, data: null, error: null })
  const [version, setVersion] = useState(0)
  const latest = useRef({ load, interval })
  useEffect(() => {
    latest.current = { load, interval }
  })
  const id = key === null || key === undefined ? null : JSON.stringify(key)

  useEffect(() => {
    if (id === null) return undefined
    let active = true
    let timer
    const run = async () => {
      let next
      try {
        next = { key: id, data: await latest.current.load(), error: null }
      } catch (error) {
        next = { key: id, data: null, error }
      }
      if (!active) return
      setState((old) => (next.error && old.key === id && old.data ? { ...old, error: next.error } : next))
      const wait = latest.current.interval?.(next.data)
      if (wait) timer = setTimeout(run, wait)
    }
    run()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [id, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  // Data of a previous key is never shown under the new one.
  const current = state.key === id && id !== null
  const data = current ? state.data : null
  const error = current ? state.error : null
  return { data, error, loading: id !== null && !data && !error, reload }
}
