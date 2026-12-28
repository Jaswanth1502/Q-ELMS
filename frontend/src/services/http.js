import axios from 'axios'

const TOKEN_KEY = 'qelms.token'

export const http = axios.create({ baseURL: '/api/v1', timeout: 60_000 })

export const session = {
  get token() {
    return sessionStorage.getItem(TOKEN_KEY)
  },
  save(token) {
    sessionStorage.setItem(TOKEN_KEY, token)
  },
  clear() {
    sessionStorage.removeItem(TOKEN_KEY)
  },
  onExpired: () => {},
}

http.interceptors.request.use((config) => {
  if (session.token) config.headers.Authorization = `Bearer ${session.token}`
  return config
})

/** Every failed request rejects with { message, details, status }. */
export async function toApiError(error) {
  let body = error.response?.data
  // Downloads ask for a Blob, so their error body arrives as one too.
  if (body instanceof Blob) {
    try {
      body = JSON.parse(await body.text())
    } catch {
      body = null
    }
  }
  const status = error.response?.status
  const fallback = status ? 'The server could not complete this request.' : 'The server cannot be reached.'
  const result = new Error(body?.error?.message ?? fallback)
  result.details = body?.error?.details ?? null
  result.status = status
  return result
}

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401 && session.token) {
      session.clear()
      session.onExpired()
    }
    throw await toApiError(error)
  },
)
