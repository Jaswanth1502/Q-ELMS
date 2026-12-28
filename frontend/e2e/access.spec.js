import { expect, test } from '@playwright/test'
import { open, signIn, watchForErrors } from './helpers'

const PAGES = ['Dashboard', 'Election Scenarios', 'Dataset Management', 'Geographical Analysis', 'Resource Management',
  'Optimisation Configuration', 'Quantum Control Centre', 'Results and Comparison', 'Reports and Exports']

test('a wrong password is refused', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Username').fill('nobody')
  await page.getByLabel('Password').fill('not-the-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Main' })).toHaveCount(0)
})

test('a viewer can open every page but change nothing', async ({ page }) => {
  const problems = watchForErrors(page)
  await signIn(page, 'viewer')
  for (const name of PAGES) {
    await open(page, name)
    await expect(page.getByRole('main').getByRole('status', { name: 'Loading' })).toHaveCount(0)
    await expect(page.getByRole('main').getByRole('button', { name: /^(Create|Generate|Import|Run|Save|Delete|New|Add)\b/ })).toHaveCount(0)
  }
  await expect(page.getByRole('button', { name: 'Users and audit' })).toHaveCount(0)
  expect(problems).toEqual([])
})

test('an administrator manages accounts and reads the audit log', async ({ page }) => {
  const username = `e2e.${Date.now()}`
  await signIn(page, 'admin')
  await page.getByRole('button', { name: 'Users and audit' }).click()
  const drawer = page.getByRole('dialog')
  await drawer.getByLabel('Username').fill(username)
  await drawer.getByLabel('Full name').fill('Test Account')
  await drawer.getByLabel('Password').fill(`pw-${Date.now()}`)
  await drawer.getByRole('button', { name: 'Add account' }).click()
  const row = drawer.getByRole('row').filter({ hasText: username })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: 'Disable' }).click()
  await expect(row.getByText('Disabled')).toBeVisible()
  await drawer.getByRole('tab', { name: 'Audit log' }).click()
  await expect(drawer.getByRole('table', { name: 'Audit log' }).getByText('admin', { exact: true }).first()).toBeVisible()
})

test('every page fits a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signIn(page, 'viewer')
  for (const name of PAGES) {
    await page.getByRole('button', { name: 'Open menu' }).click()
    await open(page, name)
    await expect(page.getByRole('main').getByRole('status', { name: 'Loading' })).toHaveCount(0)
    expect(await page.getByRole('main').evaluate((el) => el.scrollWidth - el.clientWidth), name).toBeLessThanOrEqual(0)
  }
})
