/** Classifier dictionaries (loaded once from /reference) and label helpers. */
import { reactive } from 'vue'

import { getPlatform } from '@spm/platform'
import { palettes } from '@spm/platform/src/organizationColors'

import { api, type Reference } from './api'

const state = reactive<{ ref: Reference | null; loading: Promise<Reference> | null }>({ ref: null, loading: null })

export function loadReference(): Promise<Reference> {
  // Refresh independently on page entry: a failed palette request must not block the catalog.
  void palettes.catalog.load(getPlatform().http).catch(() => {})
  if (state.ref) return Promise.resolve(state.ref)
  if (!state.loading) {
    state.loading = api.reference().then((r) => {
      state.ref = r
      return r
    })
    state.loading.catch(() => (state.loading = null))
  }
  return state.loading
}

export function useReference() {
  void loadReference()
  return state
}

type Dict = 'asset_classes' | 'statuses' | 'protection_types' | 'investor_access' | 'legal_forms' | 'yield_methods' |
  'underlying_kinds' | 'document_kinds' | 'link_kinds' | 'currencies'

export function title(dict: Dict, code: string | null | undefined): string {
  if (!code) return '—'
  return state.ref?.[dict].find((x) => x.code === code)?.title ?? code
}

export function typeTitle(code: string | null | undefined): string {
  if (!code) return '—'
  return state.ref?.product_types.find((t) => t.code === code)?.title ?? code
}

export function typeShort(code: string | null | undefined): string {
  if (!code) return '—'
  return state.ref?.product_types.find((t) => t.code === code)?.short ?? code
}

export function underlyingName(code: string): string {
  return state.ref?.known_underlyings.find((u) => u.code === code)?.name ?? code
}

export const STATUS_TAG: Record<string, 'success' | 'primary' | 'info' | 'warning' | 'danger'> = {
  planned: 'warning',
  placing: 'primary',
  outstanding: 'success',
  otc_active: 'success',
  redeemed: 'info',
  cancelled: 'danger',
}

export const PROTECTION_TAG: Record<string, 'success' | 'primary' | 'info' | 'warning' | 'danger'> = {
  full: 'success',
  partial: 'primary',
  conditional: 'warning',
  none: 'danger',
  undisclosed: 'info',
}

export function protectionLabel(type: string, level?: number | null): string {
  if (type === 'full') return 'Полная 100%'
  if (type === 'partial') return level != null ? `Частичная ${level}%` : 'Частичная'
  if (type === 'conditional') return level != null ? `Барьер ${level}%` : 'Условная'
  if (type === 'none') return 'Нет'
  return 'Не раскрыто'
}
