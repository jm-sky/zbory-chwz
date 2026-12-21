import { describe, expect, it } from 'vitest'
import { AuthRouteNames } from '@/modules/auth/config/routes'
import { UserRouteNames } from '@/modules/user/routes'
import { PublicRouteNames } from '@/router/publicRoutes'
import { routes } from './routes'
import type { RouteRecordRaw } from 'vue-router'

/**
 * Routes rendered in the authenticated layout that are still open to anonymous
 * visitors on purpose. Anything else in that layout must set `requiresAuth`, or
 * the auth guard lets anonymous users in (audit 2026-12-21: the congregation
 * edit page and own profile pages were reachable without login).
 */
const PUBLIC_IN_AUTHENTICATED_LAYOUT = new Set<string>([
  AuthRouteNames.dashboard, // anonymous dashboard shows a welcome + login CTA
  PublicRouteNames.about,
  PublicRouteNames.contact,
  PublicRouteNames.cookies,
  PublicRouteNames.privacy,
  PublicRouteNames.terms,
  UserRouteNames.publicUserProfile, // opt-in public profile; backend returns 403 otherwise
])

function flatten(records: RouteRecordRaw[]): RouteRecordRaw[] {
  return records.flatMap(r => [r, ...flatten(r.children ?? [])])
}

describe('route meta', () => {
  const all = flatten(routes)

  it('every authenticated-layout route requires auth unless explicitly public', () => {
    const offenders = all
      .filter(r => r.meta?.layout === 'authenticated')
      .filter(r => !r.meta?.requiresAuth)
      .filter(r => !PUBLIC_IN_AUTHENTICATED_LAYOUT.has(String(r.name)))
      .map(r => `${String(r.name)} (${r.path})`)

    expect(offenders).toEqual([])
  })

  it('admin routes also require auth', () => {
    const offenders = all
      .filter(r => r.meta?.requiresAdmin && !r.meta?.requiresAuth)
      .map(r => String(r.name))

    expect(offenders).toEqual([])
  })

  it('public allowlist has no stale names', () => {
    const names = new Set(all.map(r => String(r.name)))
    expect([...PUBLIC_IN_AUTHENTICATED_LAYOUT].filter(n => !names.has(n))).toEqual([])
  })
})
