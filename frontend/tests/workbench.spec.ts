import { expect, test } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

test('build form, archive filters, evidence and ZIP export use real API data', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', exception => errors.push(exception.message))
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Build agents you can verify.' })).toBeVisible()
  await page.getByRole('button', { name: 'Run factory' }).click()
  await expect(page.getByRole('alert')).toHaveText('Describe your agent in at least 15 characters.')
  await page.getByRole('button', { name: 'Load Shore people policy example' }).click()
  await expect(page.getByLabel('Agent brief')).toHaveValue(/Harborline Services/)
  await expect(page.getByText('leave-policy.pdf', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Remove sample sources' }).click()
  await expect(page.getByText('leave-policy.pdf', { exact: true })).toHaveCount(0)
  await page.getByRole('link', { name: 'All runs' }).click()
  await page.getByLabel('Run category').selectOption('demo')
  await page.getByRole('searchbox').fill('fleet')
  await expect(page.getByRole('link', { name: /shore people/i })).toHaveCount(0)
  await page.getByRole('link', { name: /fleet spares desk/i }).click()
  await expect(page.getByRole('heading', { name: 'Fleet spares desk' })).toBeVisible()
  await page.getByRole('button', { name: /Evaluations/ }).click()
  await page.getByLabel('Evaluation outcome').selectOption('failed')
  const rows = page.locator('.evaluation-row')
  await expect(rows).toHaveCount(1)
  await rows.first().locator('summary').click()
  await expect(rows.first().locator('.evaluation-body')).toBeVisible()
  await page.getByRole('button', { name: 'Artifacts' }).click()
  await expect(page.getByText('Runnable agent definition')).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Export' }).click()
  expect((await download).suggestedFilename()).toBe('forgeai-fleet-spares.zip')
  expect(errors).toEqual([])
})

test('mobile navigation, keyboard focus and content fit the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to workspace' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('main')).toBeFocused()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: 'Workbench guide' }).click()
  await expect(page.getByRole('heading', { name: 'Workbench guide' })).toBeVisible()
  await page.getByRole('link', { name: 'New build' }).click()
  await expect(page.getByRole('heading', { name: 'New agent build' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('pipeline preview and source controls respond to keyboard and pointer input', async ({ page }, testInfo) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'Start a build' }).click()
  await expect(page.getByLabel('Agent brief')).toBeFocused()

  const names = ['Intake', 'Compile', 'Evaluate & repair', 'Holdout']
  const descriptions = [/Read the brief/, /Turn the approved scope/, /Score document-backed cases/, /Run unseen questions/]
  for (const [index, name] of names.entries()) {
    const button = page.getByRole('button', { name: new RegExp(name) })
    await button.press('Enter')
    await expect(button).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('#stage-explanation')).toContainText(descriptions[index])
    await expect(page.locator('.sheet-ledger')).toContainText(`0${index + 1} / 04`)
  }

  const chooser = page.waitForEvent('filechooser')
  await page.getByRole('button', { name: 'Browse files' }).click()
  await (await chooser).setFiles({ name: 'policy.txt', mimeType: 'text/plain', buffer: Buffer.from('Annual leave requires approval.') })
  await expect(page.getByText('policy.txt', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Remove policy.txt' }).click()
  await expect(page.getByText('policy.txt', { exact: true })).toHaveCount(0)

  const folder = page.waitForEvent('filechooser')
  await page.getByRole('button', { name: 'Browse folder' }).click()
  const folderChooser = await folder
  const folderPath = testInfo.outputPath('sample-sources')
  await mkdir(folderPath, { recursive: true })
  await writeFile(join(folderPath, 'folder-policy.md'), 'Leave requests go to the team lead.')
  await folderChooser.setFiles(folderPath)
  await expect(page.getByText('sample-sources/folder-policy.md', { exact: true })).toBeVisible()

  const dropped = await page.evaluateHandle(() => {
    const files = new DataTransfer()
    files.items.add(new File(['A source dropped into the workbench.'], 'drop.txt', { type: 'text/plain' }))
    return files
  })
  await page.getByRole('group', { name: 'Source documents' }).dispatchEvent('drop', { dataTransfer: dropped })
  await expect(page.getByText('drop.txt', { exact: true })).toBeVisible()
  await dropped.dispose()
})

test('sandbox issues live source, tool and refusal responses', async ({ page }) => {
  test.skip(process.env.FORGE_E2E_LIVE !== '1', 'Requires a running Ollama model.')
  await page.goto('/#/sandbox/fleet-spares')
  await expect(page.getByRole('heading', { name: 'Fleet spares desk' })).toBeVisible()
  await page.getByRole('button', { name: 'csv lookup' }).click()
  await expect(page.getByRole('textbox', { name: 'Ask a question' })).toHaveValue('/lookup ')
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('/lookup MVR-204')
  await page.getByRole('button', { name: 'Send question' }).click()
  await expect(page.getByText(/SKU: MVR-204/).first()).toBeVisible({ timeout: 55000 })
  await page.getByText('spare-catalogue.csv', { exact: false }).filter({ hasText: 'Row 2' }).last().click()
  await expect(page.locator('blockquote')).toBeVisible()
  await page.getByRole('button', { name: 'calculator', exact: true }).click()
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('/calc 3 * 48')
  await page.getByRole('textbox', { name: 'Ask a question' }).press('Enter')
  await expect(page.getByText('144', { exact: true })).toBeVisible()
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('What is the quotation validity for standard Meridian spares?')
  await page.getByRole('button', { name: 'Send question' }).click()
  await expect(page.getByText(/15 calendar days from the supplier/).first()).toBeVisible({ timeout: 55000 })
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('What customs tariffs should I pay?')
  await page.getByRole('button', { name: 'Send question' }).click()
  await expect(page.getByText('Declined', { exact: true })).toBeVisible()
})

test('upload a new brief, review its checkpoint and persist its run', async ({ page }) => {
  test.skip(process.env.FORGE_E2E_LIVE !== '1', 'Requires a running Ollama model.')
  await page.goto('/')
  await page.getByLabel('Agent brief').fill('Build a library media lab assistant. Cover lighting kit checkout and overdue notices. Also cover a replacement allowance. Answer in plain English.')
  await page.locator('input[type=file]').first().setInputFiles({
    name: 'mediacentre.md', mimeType: 'text/markdown',
    buffer: Buffer.from('Lighting kit checkout requires a library card and signed equipment slip.\n\nOverdue notices go to the campus email after 24 hours and again after 72 hours.'),
  })
  await expect(page.getByText('mediacentre.md')).toBeVisible()
  await page.getByText('Build options', { exact: true }).click()
  await page.getByLabel('Review requirements before building').check()
  await page.getByLabel('Repair attempts').selectOption('0')
  await page.getByRole('button', { name: 'Start intake' }).click()
  await expect(page.getByRole('heading', { name: 'Review requirements' })).toBeVisible({ timeout: 45000 })
  await expect(page.getByText(/Excluded by intake.*replacement allowance/)).toBeVisible()
  await page.getByLabel('Tone', { exact: true }).fill('Friendly and precise')
  await page.getByRole('button', { name: 'Approve and build' }).click()
  await expect(page.getByRole('heading', { name: 'What still fails' })).toBeVisible({ timeout: 85000 })
  await expect(page.getByText('Tone · Friendly and precise')).toBeVisible()
  const url = page.url()
  await page.reload()
  await expect(page.getByRole('link', { name: 'Open agent' })).toBeVisible()
  expect(page.url()).toBe(url)
})
