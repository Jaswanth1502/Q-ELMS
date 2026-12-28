import { expect } from '@playwright/test'

export const chooseRole = (page, label) => page.getByRole('radio', { name: label }).check({ force: true })

/** Passwords come from the environment, so none is stored in the repository. */
export async function signIn(page, role) {
  const password = process.env[`SEED_${role.toUpperCase()}_PASSWORD`]
  if (!password) throw new Error(`Set SEED_${role.toUpperCase()}_PASSWORD to the seeded password`)
  await page.goto('/login')
  await chooseRole(page, { admin: 'Administrator', planner: 'Planner', viewer: 'Viewer' }[role])
  await page.getByLabel('Username').fill(role)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

export const open = async (page, name) => {
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name }).click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
}

/** Collects script errors and failed API calls so that a test can require that there were none. */
export function watchForErrors(page) {
  const problems = []
  page.on('pageerror', (error) => problems.push(error.message))
  page.on('response', (r) => {
    if (r.url().includes('/api/') && r.status() >= 400) problems.push(`${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`)
  })
  return problems
}
