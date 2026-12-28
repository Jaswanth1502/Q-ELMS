import { useState } from 'react'

/** Form state with validation on submit. `validate` returns an object of field -> message. */
export function useForm(initial, validate = () => ({})) {
  const [values, setValues] = useState(initial)
  const [errors, setErrors] = useState({})
  return {
    values,
    errors,
    set: (name, value) => {
      setValues((old) => ({ ...old, [name]: value }))
      setErrors((old) => ({ ...old, [name]: undefined }))
    },
    reset: setValues,
    submit: (onValid) => (event) => {
      event?.preventDefault()
      const found = Object.fromEntries(Object.entries(validate(values)).filter(([, message]) => message))
      setErrors(found)
      if (Object.keys(found).length === 0) onValid(values)
    },
  }
}
