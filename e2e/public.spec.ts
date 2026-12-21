import { expect, test } from '@playwright/test'
import { KRAKOW_ID, WARSAW_ID } from './support/fixtures'
import { isPublicEndpoint, mockApi } from './support/mockApi'

test.describe('public directory (anonymous)', () => {
  test('landing lists published congregations', async ({ page }) => {
    const api = await mockApi(page)
    await page.goto('/')

    await expect(page.getByText('Zbór E2E Warszawa')).toBeVisible()
    await expect(page.getByText('Zbór E2E Kraków')).toBeVisible()
    await page.waitForLoadState('networkidle')
    expect(api.calls.filter(c => !isPublicEndpoint(c)), 'anonymous landing must only call public API').toEqual([])
  })

  test('anonymous visitor is not told their session expired', async ({ page }) => {
    await mockApi(page)
    await page.goto('/')
    await expect(page.getByText('Zbór E2E Warszawa')).toBeVisible()
    await page.waitForLoadState('networkidle')

    await expect(page.getByRole('dialog')).toHaveCount(0)
  })

  test('search narrows the list', async ({ page }) => {
    await mockApi(page)
    await page.goto('/congregations')
    await expect(page.getByText('Zbór E2E Kraków')).toBeVisible()

    await page.getByRole('searchbox').or(page.getByPlaceholder(/szukaj|search/i)).first().fill('Warszawa')

    await expect(page.getByText('Zbór E2E Warszawa')).toBeVisible()
    await expect(page.getByText('Zbór E2E Kraków')).toBeHidden()
  })

  test('congregation detail shows address and service times', async ({ page }) => {
    const api = await mockApi(page)
    await page.goto(`/congregations/${WARSAW_ID}`)

    await expect(page.getByRole('heading', { name: 'Zbór E2E Warszawa' })).toBeVisible()
    await expect(page.getByText('ul. Testowa 1')).toBeVisible()
    await expect(page.getByText('10:00')).toBeVisible()
    await page.waitForLoadState('networkidle')
    expect(api.calls.filter(c => !isPublicEndpoint(c))).toEqual([])
  })

  test('detail page hides edit action from anonymous visitors', async ({ page }) => {
    await mockApi(page)
    await page.goto(`/congregations/${KRAKOW_ID}`)
    await expect(page.getByRole('heading', { name: 'Zbór E2E Kraków' })).toBeVisible()

    await expect(page.getByRole('link', { name: /edytuj|edit/i })).toHaveCount(0)
    await expect(page.getByRole('button', { name: /edytuj|edit/i })).toHaveCount(0)
  })

  test('unknown route renders the 404 page', async ({ page }) => {
    await mockApi(page)
    await page.goto('/this-page-does-not-exist')

    await expect(page.getByText(/404|nie znaleziono|not found/i).first()).toBeVisible()
  })
})
