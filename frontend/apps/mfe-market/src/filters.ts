/** Filter state shared by the dashboard and the catalog, kept in the URL query (links can be shared). */
import { computed } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'

import type { Query } from './api'

export const MULTI = ['issuer_group', 'product_type', 'asset_class', 'status', 'protection_type', 'investor_access',
  'currency', 'legal_form', 'underlying', 'tag'] as const
export const SINGLE = ['q', 'active', 'yield_min', 'yield_max', 'tenor_min', 'tenor_max', 'placed_from', 'placed_to',
  'autocall', 'risk_min', 'risk_max', 'has_documents', 'has_valuation'] as const

export interface Filters {
  q: string
  active: '' | 'true' | 'false'
  issuer_group: string[]
  product_type: string[]
  asset_class: string[]
  status: string[]
  protection_type: string[]
  investor_access: string[]
  currency: string[]
  legal_form: string[]
  underlying: string[]
  tag: string[]
  yield_min: number | null
  yield_max: number | null
  tenor_min: number | null
  tenor_max: number | null
  placed_from: string
  placed_to: string
  autocall: '' | 'true' | 'false'
  risk_min: number | null
  risk_max: number | null
  has_documents: '' | 'true' | 'false'
  has_valuation: '' | 'true' | 'false'
}

const arr = (v: LocationQuery[string]): string[] => (v == null ? [] : (Array.isArray(v) ? v : [v]).filter((x): x is string => !!x))
const str = (v: LocationQuery[string]): string => (Array.isArray(v) ? v[0] ?? '' : v ?? '') as string
const numOrNull = (v: LocationQuery[string]): number | null => {
  const s = str(v)
  return s === '' || Number.isNaN(Number(s)) ? null : Number(s)
}

export function filtersFromQuery(query: LocationQuery, defaults: Partial<Filters> = {}): Filters {
  const f = {
    q: str(query.q),
    active: (str(query.active) || (defaults.active ?? '')) as Filters['active'],
    yield_min: numOrNull(query.yield_min),
    yield_max: numOrNull(query.yield_max),
    tenor_min: numOrNull(query.tenor_min),
    tenor_max: numOrNull(query.tenor_max),
    placed_from: str(query.placed_from),
    placed_to: str(query.placed_to),
    autocall: str(query.autocall) as Filters['autocall'],
    risk_min: numOrNull(query.risk_min),
    risk_max: numOrNull(query.risk_max),
    has_documents: str(query.has_documents) as Filters['has_documents'],
    has_valuation: str(query.has_valuation) as Filters['has_valuation'],
  } as Filters
  for (const k of MULTI) f[k] = arr(query[k])
  if (query.active === 'all') f.active = ''
  return f
}

/** API query (drops empty values). */
export function toApiQuery(f: Filters): Query {
  const q: Query = {}
  for (const k of MULTI) if (f[k].length) q[k] = f[k]
  for (const k of SINGLE) {
    const v = f[k]
    if (v !== '' && v !== null && v !== undefined) q[k] = v as string | number
  }
  return q
}

/** URL query: like the API query, but "all statuses" is explicit when the page defaults to active only. */
export function toRouteQuery(f: Filters, defaults: Partial<Filters> = {}): Record<string, string | string[]> {
  const q: Record<string, string | string[]> = {}
  for (const [k, v] of Object.entries(toApiQuery(f))) q[k] = Array.isArray(v) ? v.map(String) : String(v)
  if (defaults.active && !f.active) q.active = 'all'
  if (defaults.active && f.active === defaults.active) delete q.active
  return q
}

export function activeFilterCount(f: Filters): number {
  let n = 0
  for (const k of MULTI) if (f[k].length) n++
  for (const k of SINGLE) if (k !== 'active' && f[k] !== '' && f[k] !== null) n++
  return n
}

export function useFilters(defaults: Partial<Filters> = {}) {
  const route = useRoute()
  const router = useRouter()
  const filters = computed(() => filtersFromQuery(route.query, defaults))
  function apply(f: Filters, extra: Record<string, string> = {}) {
    router.replace({ query: { ...toRouteQuery(f, defaults), ...extra } })
  }
  return { filters, apply }
}
