import { expect, test } from '@playwright/test'
import { regularUser, WARSAW_ID } from './support/fixtures'
import { mockApi } from './support/mockApi'

test.describe('route guards', () => {
  for (const path of [`/congregations/${WARSAW_ID}/edit`, '/profile', '/admin', '/groups', '/people-directory/persons']) {
    test(`anonymous visitor on ${path} is sent to login`, async ({ page }) => {
      const api = await mockApi(page)
      await page.goto(path)

      await expect(page).toHaveURL(/\/auth\/login/)
      expect(new URL(page.url()).searchParams.get('redirectTo')).toBe(path)
      expect(api.unexpected, 'guard must stop navigation before protected API calls').toEqual([])
    })
  }

  test('login form validates required fields', async ({ page }) => {
    await mockApi(page)
    await page.goto('/auth/login')

    await page.getByRole('button', { name: /zaloguj|sign in|log in/i }).first().click()

    await expect(page).toHaveURL(/\/auth\/login/)
    await expect(page.locator('[aria-invalid="true"]').first()).toBeVisible()
  })

  test('restored session lets the user open their profile', async ({ page }) => {
    await mockApi(page, { session: regularUser })
    await page.goto('/profile')

    await expect(page).toHaveURL(/\/profile$/)
    await expect(page.getByText(regularUser.email).first()).toBeVisible()
  })
})
