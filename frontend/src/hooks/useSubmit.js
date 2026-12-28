import { useState } from 'react'

/** Sends a sign-in or sign-up form and keeps its error on the page. On success the page is replaced. */
export function useSubmit(request) {
  const [failure, setFailure] = useState(null)
  const [busy, setBusy] = useState(false)
  const send = async (values) => {
    setBusy(true)
    setFailure(null)
    try {
      await request(values)
    } catch (error) {
      setFailure(error.message)
      setBusy(false)
    }
  }
  return { send, failure, busy }
}
