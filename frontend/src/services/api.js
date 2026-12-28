import { http } from './http'

const data = (promise) => promise.then((response) => response.data)
const get = (url, params) => data(http.get(url, { params }))
const post = (url, body) => data(http.post(url, body ?? {}))
const put = (url, body) => data(http.put(url, body))
const patch = (url, body) => data(http.patch(url, body))
const remove = (url) => data(http.delete(url))

async function download(method, url) {
  const response = await http.request({ method, url, responseType: 'blob' })
  const name = /filename="([^"]+)"/.exec(response.headers['content-disposition'] ?? '')?.[1] ?? 'download'
  const link = document.createElement('a')
  link.href = URL.createObjectURL(response.data)
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
  return name
}

export const api = {
  login: (body) => post('/auth/login', body),
  signupStatus: () => get('/auth/signup'),
  signup: (body) => post('/auth/signup', body),
  me: () => get('/auth/me'),
  users: () => get('/users'),
  createUser: (body) => post('/users', body),
  updateUser: (id, body) => patch(`/users/${id}`, body),
  auditLogs: (params) => get('/audit-logs', params),

  dashboard: (scenarioId) => get('/dashboard', { scenario_id: scenarioId }),
  elections: () => get('/elections'),
  createElection: (body) => post('/elections', body),
  districts: () => get('/districts'),
  district: (id) => get(`/districts/${id}`),

  scenarios: (params) => get('/scenarios', params),
  createScenario: (body) => post('/scenarios', body),
  updateScenario: (id, body) => patch(`/scenarios/${id}`, body),
  deleteScenario: (id) => remove(`/scenarios/${id}`),
  duplicateScenario: (id, name) => post(`/scenarios/${id}/duplicate`, { name }),

  datasets: (scenarioId) => get(`/scenarios/${scenarioId}/datasets`),
  generateDataset: (scenarioId, body) => post(`/scenarios/${scenarioId}/datasets/generate`, body),
  importDataset: (scenarioId, form) => post(`/scenarios/${scenarioId}/datasets/import`, form),
  zones: (id) => get(`/datasets/${id}/zones`),
  candidates: (id) => get(`/datasets/${id}/candidates`),
  exportRecords: (id, kind) => download('get', `/datasets/${id}/${kind}/csv`),
  validateDataset: (id) => post(`/datasets/${id}/validate`),
  activateDataset: (id) => post(`/datasets/${id}/activate`),
  deleteDataset: (id) => remove(`/datasets/${id}`),

  pollingMap: (state) => get(`/states/${encodeURIComponent(state)}/polling-map`),
  pollingSite: (id) => get(`/polling-sites/${id}`),
  planConstituency: (state, number, body) => post(`/states/${encodeURIComponent(state)}/constituencies/${number}/scenario`, body),
  coverage: (scenarioId, params) => get(`/scenarios/${scenarioId}/coverage`, params),
  allocation: (runId) => get(`/runs/${runId}/allocation`),

  resources: (scenarioId) => get(`/scenarios/${scenarioId}/resources`),
  addInventory: (scenarioId, kind, body) => post(`/scenarios/${scenarioId}/resources/${kind}/inventory`, body),
  updateInventory: (scenarioId, kind, id, body) =>
    put(`/scenarios/${scenarioId}/resources/${kind}/inventory/${id}`, body),
  deleteInventory: (scenarioId, kind, id) => remove(`/scenarios/${scenarioId}/resources/${kind}/inventory/${id}`),
  setNorm: (scenarioId, kind, body) => put(`/scenarios/${scenarioId}/resources/${kind}/norm`, body),

  configurations: (scenarioId) => get(`/scenarios/${scenarioId}/configurations`),
  createConfiguration: (scenarioId, body) => post(`/scenarios/${scenarioId}/configurations`, body),
  updateConfiguration: (scenarioId, id, body) => put(`/scenarios/${scenarioId}/configurations/${id}`, body),
  deleteConfiguration: (scenarioId, id) => remove(`/scenarios/${scenarioId}/configurations/${id}`),
  precheck: (scenarioId, configurationId) =>
    post(`/scenarios/${scenarioId}/precheck`, { configuration_id: configurationId }),

  runs: (params) => get('/runs', params),
  startRun: (scenarioId, body) => post(`/scenarios/${scenarioId}/runs`, body),
  cancelRun: (id) => post(`/runs/${id}/cancel`),
  deleteRun: (id) => remove(`/runs/${id}`),
  result: (runId) => get(`/runs/${runId}/result`),
  comparison: (scenarioId) => get(`/scenarios/${scenarioId}/comparison`),

  previewQuantum: (scenarioId, body) => post(`/scenarios/${scenarioId}/quantum/preview`, body),
  experiments: (runId) => get(`/runs/${runId}/experiments`),
  experiment: (id) => get(`/experiments/${id}`),

  reports: (scenarioId) => get(`/scenarios/${scenarioId}/reports`),
  exportAllocation: (runId, format) => download('post', `/runs/${runId}/reports/${format}`),
  exportComparison: (scenarioId, format) => download('post', `/scenarios/${scenarioId}/reports/${format}`),
}
