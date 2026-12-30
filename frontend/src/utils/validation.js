/** Validators return an error message, or undefined when the value is fine. */
export const text = (value, min = 2, max = 120) => {
  const length = (value ?? '').trim().length
  if (length < min) return min === 1 || length === 0 ? 'Required' : `At least ${min} characters`
  if (length > max) return `At most ${max} characters`
}

export const username = (value) =>
  /^[a-z0-9._@+-]{3,60}$/.test(value) ? undefined : 'Use an email in lowercase, or 3 or more lowercase letters, digits, dots or dashes'

export const number = (value, { min = -Infinity, max = Infinity, integer = false } = {}) => {
  if (value === '' || value === null || value === undefined || Number.isNaN(Number(value))) return 'Enter a number'
  const n = Number(value)
  if (integer && !Number.isInteger(n)) return 'Enter a whole number'
  if (n < min) return `Must be at least ${min}`
  if (n > max) return `Must be at most ${max}`
}

export const chosen = (value) => (value === '' || value === null || value === undefined ? 'Choose an option' : undefined)
