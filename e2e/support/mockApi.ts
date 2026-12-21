import { congregations, detailFor, regularUser } from './fixtures'
import type { Page, Route } from '@playwright/test'

/**
 * Backend stand-in for e2e: every `/api/**` call is answered here, so the suite
 * needs neither Docker nor a database. Unknown endpoints answer 401 — the same
 * thing the real backend says to an anonymous caller — and are recorded in
 * `unexpected`, which lets a test assert that public pages only touch the
 * public API.
 */
export interface MockApiOptions {
  /** Restore a session from the refresh cookie (logged-in user). */
  session?: typeof regularUser | null
}

export interface MockApi {
  /** `METHOD /path` of calls with no mock that fell through to 401. */
  unexpected: string[]
  /** `METHOD /path` of every API call, in order. */
  calls: string[]
}

const PUBLIC_ENDPOINTS: RegExp[] = [
  /^GET \/api\/auth\/csrf-token$/,
  /^POST \/api\/auth\/refresh$/,
  /^GET \/api\/congregations$/,
  /^GET \/api\/congregations\/detailed$/,
  /^GET \/api\/congregations\/[^/]+\/detail$/,
]

function json(route: Route, status: number, body: unknown) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
}

export async function mockApi(page: Page, options: MockApiOptions = {}): Promise<MockApi> {
  const session = options.session ?? null
  const api: MockApi = { unexpected: [], calls: [] }

  await page.route('**/api/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const key = `${request.method()} ${url.pathname.replace(/\/$/, '')}`
    api.calls.push(key)

    if (key === 'GET /api/auth/csrf-token') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        headers: { 'set-cookie': 'csrf_token=e2e-csrf; Path=/; SameSite=Lax' },
        body: JSON.stringify({ csrf_token: 'e2e-csrf' }),
      })
    }
    if (key === 'POST /api/auth/refresh') {
      return session
        ? json(route, 200, { accessToken: 'e2e-access-token', tokenType: 'bearer', expiresIn: 900 })
        : json(route, 401, { detail: 'Refresh token missing' })
    }
    if (key === 'GET /api/auth/me' && session) {
      return json(route, 200, session)
    }
    if (key === 'GET /api/congregations/detailed') {
      return json(route, 200, { congregations })
    }
    if (key === 'GET /api/congregations') {
      return json(route, 200, { tenants: [], total: 0 })
    }
    const detail = key.match(/^GET \/api\/congregations\/([^/]+)\/detail$/)
    if (detail) {
      const body = detailFor(detail[1]!)
      return body ? json(route, 200, body) : json(route, 404, { detail: 'Congregation not found' })
    }
    if (key === 'GET /api/tenants' && session) {
      return json(route, 200, { tenants: [], total: 0 })
    }

    api.unexpected.push(key)
    return json(route, 401, { detail: 'Not authenticated' })
  })

  return api
}

export function isPublicEndpoint(call: string): boolean {
  return PUBLIC_ENDPOINTS.some(re => re.test(call))
}
