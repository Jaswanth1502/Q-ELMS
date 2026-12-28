/* global document -- findDot runs inside the page. */
import { expect, test } from '@playwright/test'
import { open, signIn, watchForErrors } from './helpers'

/** Finds a visible dot by its colour on the map canvas, nearest the middle first. */
const findDot = (page, rgb) => page.evaluate(([red, green, blue]) => {
  const canvas = document.querySelector('.leaflet-overlay-pane canvas')
  const box = canvas.getBoundingClientRect()
  const frame = canvas.closest('.leaflet-container').getBoundingClientRect()
  const { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height)
  const middle = [frame.x + frame.width / 2, frame.y + frame.height / 2]
  let best = null
  for (let y = 0; y < canvas.height; y += 2) for (let x = 0; x < canvas.width; x += 2) {
    const i = (y * canvas.width + x) * 4
    if (data[i] !== red || data[i + 1] !== green || data[i + 2] !== blue || data[i + 3] !== 255) continue
    const point = [box.x + (x * box.width) / canvas.width, box.y + (y * box.height) / canvas.height]
    const distance = Math.hypot(point[0] - middle[0], point[1] - middle[1])
    if (!best || distance < best.distance) best = { point, distance }
  }
  return best?.point
}, rgb)

test('a planner opens a published station and plans its constituency', async ({ page }) => {
  const problems = watchForErrors(page)
  const name = `Real stations ${Date.now()}`
  await signIn(page, 'planner')
  await expect(page.getByLabel('Scenario', { exact: true }).locator('option:checked')).toHaveText('Vijayawada Central, real stations')
  await open(page, 'Geographical Analysis')
  const map = page.getByRole('region', { name: 'Map of Andhra Pradesh' })
  await expect(map).toBeVisible()
  await expect(page.getByLabel('Show', { exact: true }).locator('option')).toHaveCount(29)

  await page.getByLabel('Show', { exact: true }).selectOption({ label: 'NTR' })
  await page.getByRole('button', { name: 'Map layers' }).click()
  await page.getByLabel('Voter zones').uncheck()
  await page.keyboard.press('Escape')
  await map.scrollIntoViewIfNeeded()
  await page.waitForTimeout(600) // The canvas repaints after the change.
  await page.mouse.click(...await findDot(page, [22, 132, 199]))
  await expect(map.getByText('Election Commission, 2017')).toBeVisible()
  await expect(map.getByText(/\(estimate\)/)).toBeVisible()

  await page.getByLabel('Constituency', { exact: true }).selectOption({ label: await page.getByRole('option', { name: /^79 / }).textContent() })
  await page.getByLabel('Election', { exact: true }).selectOption({ index: 1 })
  await page.getByLabel('Scenario name').fill(name)
  await page.getByRole('button', { name: 'Create scenario' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Optimisation Configuration' })).toBeVisible()
  await expect(page.getByLabel('Scenario', { exact: true }).locator('option:checked')).toHaveText(name)
  await page.getByRole('button', { name: 'Run classical solver' }).click()
  await expect(page.getByRole('table', { name: 'Runs' }).getByText('Completed', { exact: true })).toBeVisible({ timeout: 120_000 })

  await open(page, 'Election Scenarios')
  await page.getByRole('button', { name: `Delete ${name}` }).click()
  await page.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(page.getByRole('cell', { name })).toHaveCount(0)
  expect(problems).toEqual([])
})

test('the dashboard shows the published stations first', async ({ page }) => {
  const problems = watchForErrors(page)
  await signIn(page, 'viewer')
  const map = page.getByRole('region', { name: 'Map of Andhra Pradesh' })
  await map.scrollIntoViewIfNeeded()
  // Dots are smaller than a pixel grid step until the map is closer.
  for (let n = 0; n < 3; n += 1) {
    await page.getByRole('button', { name: 'Zoom in' }).click()
    await page.waitForTimeout(500)
  }
  await expect.poll(() => findDot(page, [22, 132, 199])).toBeTruthy()
  await page.getByRole('tab', { name: 'Vijayawada Central, real stations' }).click()
  await expect(page.getByRole('region', { name: 'District map' })).toBeVisible()
  await page.getByRole('tab', { name: 'Andhra Pradesh' }).click()
  await page.getByRole('link', { name: 'Open the map page' }).click()
  await expect(page.getByRole('tab', { name: 'Andhra Pradesh' })).toHaveAttribute('aria-selected', 'true')
  await expect(map).toBeVisible()
  expect(problems).toEqual([])
})
