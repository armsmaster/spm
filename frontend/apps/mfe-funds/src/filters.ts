/** Filter state shared by the overview, the catalog and the companies page, kept in the URL query (links can be shared). */
import { computed } from 'vue'
import { useRoute, useRouter, type LocationQuery } from 'vue-router'

import type { Query } from './api'

export const MULTI = ['management_company', 'fund_type', 'asset_class', 'status', 'investor_access', 'management_style',
  'payout_policy', 'uk_link_status', 'tag'] as const
export const SINGLE = ['q', 'has_payouts', 'nav_min', 'nav_max', 'ter_min', 'ter_max', 'fee_min', 'fee_max', 'has_documents'] as const

export interface Filters {
  q: string
  management_company: string[]
  fund_type: string[]
  asset_class: string[]
  status: string[]
  investor_access: string[]
  management_style: string[]
  payout_policy: string[]
  uk_link_status: string[]
  tag: string[]
  has_payouts: '' | 'true' | 'false'
  nav_min: number | null
  nav_max: number | null
  ter_min: number | null
  ter_max: number | null
  fee_min: number | null
  fee_max: number | null
  has_documents: '' | 'true' | 'false'
}

const arr = (v: LocationQuery[string]): string[] => (v == null ? [] : (Array.isArray(v) ? v : [v]).filter((x): x is string => !!x))
const str = (v: LocationQuery[string]): string => (Array.isArray(v) ? v[0] ?? '' : v ?? '') as string
const numOrNull = (v: LocationQuery[string]): number | null => {
  const s = str(v)
  return s === '' || Number.isNaN(Number(s)) ? null : Number(s)
}

export function filtersFromQuery(query: LocationQuery): Filters {
  const f = {
    q: str(query.q),
    has_payouts: str(query.has_payouts) as Filters['has_payouts'],
    nav_min: numOrNull(query.nav_min),
    nav_max: numOrNull(query.nav_max),
    ter_min: numOrNull(query.ter_min),
    ter_max: numOrNull(query.ter_max),
    fee_min: numOrNull(query.fee_min),
    fee_max: numOrNull(query.fee_max),
    has_documents: str(query.has_documents) as Filters['has_documents'],
  } as Filters
  for (const k of MULTI) f[k] = arr(query[k])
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

export function toRouteQuery(f: Filters): Record<string, string | string[]> {
  const q: Record<string, string | string[]> = {}
  for (const [k, v] of Object.entries(toApiQuery(f))) q[k] = Array.isArray(v) ? v.map(String) : String(v)
  return q
}

export function activeFilterCount(f: Filters): number {
  let n = 0
  for (const k of MULTI) if (f[k].length) n++
  for (const k of SINGLE) if (f[k] !== '' && f[k] !== null) n++
  return n
}

/** Filters and the chosen period from the URL; apply() keeps the other query parameters (period, sort …). */
export function useFilters() {
  const route = useRoute()
  const router = useRouter()
  const filters = computed(() => filtersFromQuery(route.query))
  const period = computed(() => str(route.query.period) || null)
  function keep(): Record<string, string> {
    const out: Record<string, string> = {}
    for (const k of ['period', 'sort', 'order', 'tab']) {
      const v = str(route.query[k])
      if (v) out[k] = v
    }
    return out
  }
  function apply(f: Filters) {
    router.replace({ query: { ...toRouteQuery(f), ...keep() } })
  }
  function setPeriod(code: string | null) {
    const q = { ...route.query } as Record<string, any>
    if (code) q.period = code
    else delete q.period
    router.replace({ query: q })
  }
  return { filters, period, apply, setPeriod }
}
