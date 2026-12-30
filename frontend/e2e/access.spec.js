import { expect, test } from '@playwright/test'
import { chooseRole, open, signIn, watchForErrors } from './helpers'

const PAGES = ['Dashboard', 'Election Scenarios', 'Dataset Management', 'Geographical Analysis', 'Resource Management',
  'Optimisation Configuration', 'Quantum Control Centre', 'Results and Comparison', 'Reports and Exports']

test('a wrong password is refused', async ({ page }) => {
  await page.goto('/login')
  await chooseRole(page, 'Viewer')
  await page.getByLabel('Username').fill('nobody')
  await page.getByLabel('Password').fill('not-the-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Main' })).toHaveCount(0)
})

test('a visitor creates a viewer account and becomes a planner only through an administrator', async ({ page }) => {
  const problems = watchForErrors(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: /Plan polling stations/ })).toBeVisible()
  for (const image of await page.getByRole('main').getByRole('img').all()) {
    await image.scrollIntoViewIfNeeded()
    await expect.poll(() => image.evaluate((el) => el.naturalWidth)).toBeGreaterThan(0)
  }
  await page.getByRole('link', { name: 'Create an account' }).click()
  const username = `e2e.${Date.now()}`
  await expect(page.getByRole('radio')).toHaveCount(0)
  await page.getByLabel('Full name').fill('Test Visitor')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(`pw-${username}`)
  await page.getByLabel('Repeat password').fill(`pw-${username}`)
  await page.getByRole('button', { name: 'Sign up' }).click()
  await open(page, 'Election Scenarios')
  await expect(page.getByRole('button', { name: 'Create scenario' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { level: 1, name: /Plan polling stations/ })).toBeVisible()
  expect(problems).toEqual([])

  await signIn(page, 'admin')
  await page.getByRole('button', { name: 'Users and audit' }).click()
  await page.getByLabel(`Role of ${username}`).selectOption('planner')
  await expect(page.getByText('Account updated')).toBeVisible()
  await expect(page.getByLabel(`Role of ${username}`)).toHaveValue('planner')
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click()
  await page.getByRole('button', { name: 'Sign out' }).click()

  await page.goto('/login')
  await chooseRole(page, 'Viewer')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(`pw-${username}`)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toContainText('Choose Planner')
  await chooseRole(page, 'Planner')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await open(page, 'Election Scenarios')
  await expect(page.getByRole('button', { name: 'Create scenario' }).first()).toBeVisible()
})

test('a viewer can open every page but change nothing', async ({ page }) => {
  const problems = watchForErrors(page)
  await signIn(page, 'viewer')
  for (const name of PAGES) {
    await open(page, name)
    await expect(page.getByRole('main').getByRole('status', { name: 'Loading' })).toHaveCount(0)
    await expect(page.getByRole('main').getByRole('button', { name: /^(Create|Generate|Import|Save|Delete|New|Add)\b|^Run \w/ })).toHaveCount(0)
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

test('an administrator can sign in to the planner area', async ({ page }) => {
  await page.goto('/login')
  await chooseRole(page, 'Planner')
  await page.getByLabel('Username').fill('admin')
  await page.getByLabel('Password').fill(process.env.SEED_ADMIN_PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await open(page, 'Election Scenarios')
  await expect(page.getByRole('button', { name: 'Create scenario' }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'Users and audit' })).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Users and audit' })).toHaveCount(0)
})

test('every page fits a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Create an account' })).toBeVisible()
  expect(await page.locator('html').evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(0)
  await signIn(page, 'viewer')
  for (const name of PAGES) {
    await page.getByRole('button', { name: 'Open menu' }).click()
    await open(page, name)
    await expect(page.getByRole('main').getByRole('status', { name: 'Loading' })).toHaveCount(0)
    expect(await page.getByRole('main').evaluate((el) => el.scrollWidth - el.clientWidth), name).toBeLessThanOrEqual(0)
  }
  await page.getByRole('button', { name: 'Open menu' }).click()
  await open(page, 'Geographical Analysis')
  await expect(page.getByRole('table', { name: 'Districts' })).toBeVisible()
  await expect(page.getByText('Plan a constituency')).toHaveCount(0)
  expect(await page.getByRole('main').evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(0)
})
