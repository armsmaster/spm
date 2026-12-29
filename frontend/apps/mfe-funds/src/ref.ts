/** Classifier dictionaries (loaded once from /reference) and label helpers. */
import { reactive } from 'vue'

import { getPlatform } from '@spm/platform'
import { palettes } from '@spm/platform/src/organizationColors'

import { api, type Reference } from './api'

const state = reactive<{ ref: Reference | null; loading: Promise<Reference> | null }>({ ref: null, loading: null })

export function loadReference(): Promise<Reference> {
  // Refresh independently on page entry: a failed palette request must not block the catalog.
  void palettes.funds.load(getPlatform().http).catch(() => {})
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

type Dict = 'fund_types' | 'asset_classes' | 'statuses' | 'investor_access' | 'management_styles' | 'payout_policies' |
  'uk_link_statuses' | 'link_kinds' | 'document_kinds' | 'currencies'

export function title(dict: Dict, code: string | null | undefined): string {
  if (!code) return '–'
  return state.ref?.[dict].find((x) => x.code === code)?.title ?? code
}

export function fundTypeShort(code: string | null | undefined): string {
  if (!code) return '–'
  return state.ref?.fund_types.find((t) => t.code === code)?.short ?? code
}

export function classNote(code: string | null | undefined): string | null {
  return state.ref?.asset_classes.find((x) => x.code === code)?.note ?? null
}

export const STATUS_TAG: Record<string, 'success' | 'primary' | 'info' | 'warning' | 'danger'> = {
  active: 'success',
  forming: 'primary',
  terminating: 'warning',
  terminated: 'info',
}

export const ACCESS_SHORT: Record<string, string> = { retail: 'все', qualified: 'квал', undisclosed: '?' }

/** Funds that pay income to unit holders (the payout policy is known and is not «none»). */
export function paysOut(policy: string | null | undefined): boolean {
  return !!policy && policy !== 'none' && policy !== 'undisclosed'
}
