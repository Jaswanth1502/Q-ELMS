import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { open, signIn, watchForErrors } from './helpers'

const STARTS = { pdf: '%PDF-', xlsx: 'PK' }

test('a planner goes from a new scenario to a report', async ({ page }) => {
  const problems = watchForErrors(page)
  const name = `Journey ${Date.now()}`
  await signIn(page, 'planner')

  await test.step('create a scenario', async () => {
    await open(page, 'Election Scenarios')
    await page.getByRole('button', { name: 'Create scenario' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('Scenario name').fill(name)
    await dialog.getByLabel('Election', { exact: true }).selectOption({ label: 'Synthetic General Election 2027 (18 Apr 2027)' })
    await dialog.getByLabel('District').selectOption({ label: 'Kaveri Central (synthetic), Karnataka' })
    await dialog.getByRole('button', { name: 'Create scenario' }).click()
    await expect(page.getByLabel('Scenario', { exact: true }).locator('option:checked')).toHaveText(name)
  })

  await test.step('generate and validate a dataset', async () => {
    await open(page, 'Dataset Management')
    await expect(page.getByText('This scenario has no dataset')).toBeVisible()
    await page.getByRole('button', { name: 'Generate synthetic data' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('Demand zones').fill('10')
    await dialog.getByLabel('Candidate locations').fill('5')
    await dialog.getByLabel('Random seed').fill('2')
    await dialog.getByRole('button', { name: 'Generate' }).click()
    await expect(page.getByText('Version 1 created and activated')).toBeVisible()
    await page.getByRole('button', { name: 'Validate again' }).click()
    await expect(page.getByText('Validation finished')).toBeVisible()
    await expect(page.getByRole('table', { name: 'Dataset versions' }).getByText('Valid', { exact: true })).toBeVisible()
  })

  await test.step('configure the optimisation', async () => {
    await open(page, 'Optimisation Configuration')
    await page.getByRole('tab', { name: 'Quantum and hybrid' }).click()
    await page.getByLabel('Qubit limit per subproblem').fill('10')
    await page.getByLabel('Angle optimiser iterations').fill('30')
    await page.getByRole('button', { name: 'Save configuration' }).click()
    await expect(page.getByText('Configuration saved')).toBeVisible()
    await page.reload()
    await page.getByRole('tab', { name: 'Quantum and hybrid' }).click()
    await expect(page.getByLabel('Qubit limit per subproblem')).toHaveValue('10')
  })

  await test.step('execute the three solvers', async () => {
    const runs = page.getByRole('table', { name: 'Runs' })
    for (const [index, solver] of ['classical', 'quantum', 'hybrid'].entries()) {
      await page.getByRole('button', { name: `Run ${solver} solver` }).click()
      await expect(runs.getByText('Completed', { exact: true })).toHaveCount(index + 1, { timeout: 120_000 })
    }
  })

  await test.step('inspect the quantum experiment', async () => {
    await open(page, 'Quantum Control Centre')
    await expect(page.getByText(/not on quantum hardware/).first()).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Execution' })).toBeVisible()
  })

  await test.step('compare results', async () => {
    await open(page, 'Results and Comparison')
    const table = page.getByRole('table', { name: 'Comparison' })
    await expect(table.getByRole('row')).toHaveCount(4)
    await expect(table.getByText('Baseline', { exact: true })).toBeVisible()
    await expect(table.getByText('Part only')).toBeVisible()
    await expect(page.getByText(/proven optimal, so no plan can cost less/)).toBeVisible()
    await expect(page.getByLabel('Satisfied')).toHaveCount(10)
  })

  await test.step('view the allocation on the map', async () => {
    await open(page, 'Geographical Analysis')
    await page.getByRole('tab', { name: 'Scenario map' }).click()
    await expect(page.getByRole('heading', { name: 'Plan summary' })).toBeVisible()
    const shapes = page.locator('.leaflet-overlay-pane path')
    await expect(shapes).not.toHaveCount(0)
    const all = await shapes.count()
    await page.getByRole('button', { name: 'Map layers' }).click()
    await page.getByLabel('Demand zones').uncheck()
    await expect(shapes).toHaveCount(all - 10)
    await page.getByLabel('Street map').uncheck()
    await expect(page.locator('.leaflet-tile')).toHaveCount(0)
    await page.keyboard.press('Escape')
    await expect(page.getByLabel('Street map')).toHaveCount(0)
    await page.getByRole('button', { name: 'Show the whole district' }).click()
    await page.getByRole('tab', { name: 'Zone assignments' }).click()
    await expect(page.getByRole('table', { name: 'Zone assignments' }).getByRole('row')).toHaveCount(11)
  })

  await test.step('generate reports', async () => {
    await open(page, 'Reports and Exports')
    const card = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Station allocation' }) })
    for (const [label, format] of [['PDF report', 'pdf'], ['Excel workbook', 'xlsx'], ['Stations CSV', 'csv'], ['GeoJSON map', 'geojson'], ['JSON data', 'json']]) {
      const started = page.waitForEvent('download')
      await card.getByRole('button', { name: label }).click()
      const file = await started
      expect(file.suggestedFilename()).toMatch(new RegExp(`\\.${format}$`))
      const content = await readFile(await file.path())
      if (STARTS[format]) expect(content.subarray(0, STARTS[format].length).toString()).toBe(STARTS[format])
      if (format.endsWith('json')) expect(JSON.parse(content.toString())).toBeTruthy()
      if (format === 'csv') expect(content.toString().trim().split('\n').length).toBeGreaterThan(1)
    }
    await expect(page.getByRole('table', { name: 'Export history' }).getByRole('row')).toHaveCount(6)
  })

  await test.step('see the outcome on the dashboard, then delete the scenario', async () => {
    await open(page, 'Dashboard')
    await expect(page.getByText(/Classical \(CP-SAT\), run \d+/)).toBeVisible()
    await open(page, 'Election Scenarios')
    await page.getByRole('button', { name: `Delete ${name}` }).click()
    await page.getByRole('button', { name: 'Delete permanently' }).click()
    await expect(page.getByRole('cell', { name })).toHaveCount(0)
  })
  expect(problems).toEqual([])
})

test('an impossible configuration is reported as infeasible', async ({ page }) => {
  await signIn(page, 'planner')
  const name = `Impossible ${Date.now()}`
  await open(page, 'Election Scenarios')
  await page.getByRole('button', { name: 'Duplicate Compact pilot' }).click()
  await page.getByRole('dialog').getByLabel('Scenario name').fill(name)
  await page.getByRole('dialog').getByRole('button', { name: 'Duplicate' }).click()
  await expect(page.getByLabel('Scenario', { exact: true }).locator('option:checked')).toHaveText(name)
  await open(page, 'Optimisation Configuration')
  await page.getByRole('tab', { name: 'Constraints' }).click()
  await page.getByLabel('Maximum travel distance (km)').fill('0.1')
  await page.getByRole('button', { name: 'Save configuration' }).click()
  await expect(page.getByText('No feasible plan exists for this configuration')).toBeVisible()
  await page.getByRole('button', { name: 'Run classical solver' }).click()
  await expect(page.getByRole('table', { name: 'Runs' }).getByText('Infeasible').first()).toBeVisible({ timeout: 30_000 })
  await open(page, 'Results and Comparison')
  await expect(page.getByLabel('Broken').first()).toBeVisible()
  await expect(page.getByLabel('Satisfied')).toHaveCount(0)
  await open(page, 'Reports and Exports')
  await expect(page.getByText('No feasible plan to export')).toBeVisible()
  await open(page, 'Election Scenarios')
  await page.getByRole('button', { name: `Delete ${name}` }).click()
  await page.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(page.getByRole('cell', { name })).toHaveCount(0)
})
