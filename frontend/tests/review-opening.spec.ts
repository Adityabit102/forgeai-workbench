import { expect, test } from '@playwright/test'

const base = process.env.FORGE_REVIEW_TEST_URL
const password = process.env.FORGE_REVIEW_TEST_PASSWORD

test('reviewer sign-in shows the transition until the workbench loads', async ({ page }) => {
  test.skip(!base || !password, 'Requires a local reviewer-form instance.')
  await page.goto(`${base}/review-login`)
  await page.getByLabel('Password', { exact: true }).fill('incorrect-synthetic-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('The username or password was incorrect')

  await page.route('**/review-login', route => route.abort(), { times: 1 })
  await page.getByLabel('Password', { exact: true }).fill(password!)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Sign-in could not complete')

  await page.route('**/review-login', async route => {
    if (route.request().method() === 'POST') await new Promise(resolve => setTimeout(resolve, 500))
    await route.continue()
  })
  let releaseWorkspace!: () => void
  const workspaceReady = new Promise<void>(resolve => { releaseWorkspace = resolve })
  await page.route('**/api/workspace', async route => {
    await workspaceReady
    await route.continue()
  })

  await page.getByLabel('Password', { exact: true }).fill(password!)
  const submit = page.getByRole('button', { name: 'Sign in', exact: true }).click()
  try {
    await expect(page.getByText('Checking reviewer access')).toBeVisible()
    await expect(page.getByText('Opening the workbench')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Build agents you can verify.' })).toHaveCount(0)
  } finally {
    releaseWorkspace()
  }
  await submit
  await expect(page.getByRole('heading', { name: 'Build agents you can verify.' })).toBeVisible()
  await expect(page).toHaveURL(`${base}/`)
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Build agents you can verify.' })).toBeVisible()
  await expect(page.getByText('Opening the workbench')).toHaveCount(0)
})
