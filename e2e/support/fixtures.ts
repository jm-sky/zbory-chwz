import type { ICongregationDetail, ICongregationDetailed } from '@/modules/congregations/types/congregation.types'

export const WARSAW_ID = '01JE2EWARSAW0000000000000A'
export const KRAKOW_ID = '01JE2EKRAKOW0000000000000B'

export const congregations: ICongregationDetailed[] = [
  {
    id: WARSAW_ID,
    name: 'Zbór E2E Warszawa',
    status: 'published',
    createdAt: '2026-01-01T00:00:00Z',
    type: 'church',
    city: 'Warszawa',
    street: 'ul. Testowa 1',
    postal_code: '00-001',
    province: 'mazowieckie',
    country: 'PL',
    latitude: 52.2297,
    longitude: 21.0122,
    service_times: [{ day: 'sunday', time: '10:00', description: 'Nabożeństwo' }],
    card_contacts: [{ name: 'Jan Pastor', title: 'Pastor', phone: '+48 600 000 001' }],
  },
  {
    id: KRAKOW_ID,
    name: 'Zbór E2E Kraków',
    status: 'published',
    createdAt: '2026-01-01T00:00:00Z',
    type: 'church',
    city: 'Kraków',
    street: 'ul. Próbna 2',
    postal_code: '30-001',
    province: 'małopolskie',
    country: 'PL',
    latitude: 50.0647,
    longitude: 19.945,
    service_times: [{ day: 'sunday', time: '11:00' }],
    card_contacts: [],
  },
]

export function detailFor(id: string, overrides: Partial<ICongregationDetail> = {}): ICongregationDetail | null {
  const base = congregations.find(c => c.id === id)
  if (!base) return null
  return {
    id: base.id,
    name: base.name,
    status: base.status,
    createdAt: base.createdAt,
    city: base.city,
    street: base.street,
    postal_code: base.postal_code,
    province: base.province,
    country: base.country,
    latitude: base.latitude,
    longitude: base.longitude,
    service_times: base.service_times ?? [],
    card_contacts: base.card_contacts ?? [],
    branches: [],
    canManage: false,
    ...overrides,
  }
}

export const regularUser = {
  id: '01JE2EUSER000000000000000C',
  name: 'E2E User',
  email: 'e2e@example.test',
  isActive: true,
  isAdmin: false,
  isOwner: false,
  isPremium: false,
  isEmailVerified: true,
  createdAt: '2026-01-01T00:00:00Z',
}
