import { downloadFile, getPlatform, openFile } from '@spm/platform'

export const BASE = '/api/catalog'
const http = () => getPlatform().http

export type Query = Record<string, string | number | boolean | null | undefined | Array<string | number>>

export interface ProductListItem {
  id: string
  key: string
  isin: string | null
  issuer_group: string
  issuer: string | null
  series: string
  name: string | null
  status: string
  placement_date: string | null
  maturity_date: string | null
  tenor_years: number | null
  product_type: string
  subtype: string | null
  asset_class: string
  underlying_codes: string[]
  protection_type: string
  protection_level: number | null
  investor_access: string
  currency: string | null
  legal_form: string | null
  risk_rating: number | null
  target_yield_pa: number | null
  moderate_pa: number | null
  moderate_compound_pa: number | null
  coupon_pa: number | null
  issue_price_pct: number | null
  autocall: boolean | null
  issue_amount: number | null
  placed_amount: number | null
  tags: string[]
  document_count: number
  last_margin_pct: number | null
  last_margin_pa: number | null
  created_at: string
  updated_at: string
}

export interface Page<T> {
  items: T[]
  total: number
}

/** Normalized card (format spm.products.v1). Every block is optional in storage (empty values are dropped). */
export interface Card {
  key: string
  isin?: string
  issuer_group: string
  issuer?: string
  series: string
  name?: string
  status: string
  dates?: { placement?: string; maturity?: string; book_period?: string }
  tenor_years?: number
  classification: { product_type: string; subtype?: string; mechanics?: string }
  underlying: {
    asset_class: string
    description?: string
    items?: Array<{ code: string; name?: string; kind?: string; isin?: string; weight_pct?: number; note?: string }>
  }
  protection: { type: string; level_pct?: number; description?: string }
  investor_access: string
  income?: {
    description?: string
    target_yield_pa?: number
    target_yield_text?: string
    coupon_frequency?: string
    autocall?: boolean
    autocall_description?: string
  }
  terms?: Record<string, number | string | boolean>
  scenarios?: { moderate_pa?: number; positive_pa?: number; negative_pa?: number; stress_pa?: number; method?: string; horizon_years?: number }
  risk_rating?: number
  pricing?: {
    issue_price_pct?: number
    issue_price_text?: string
    nominal?: number
    nominal_text?: string
    min_investment?: number
    min_investment_text?: string
    currency?: string
    currency_text?: string
  }
  volume?: { issue_amount?: number; placed_amount?: number; placed_quantity?: number; note?: string }
  legal_form?: string
  texts?: {
    description?: string
    investor_view?: string
    key_risks?: string
    costs?: string
    early_exit?: string
    legal_form?: string
  }
  links?: Array<{ kind: string; title?: string; url: string }>
  quality?: { sources?: string; discrepancies?: string; gaps?: string }
  analyst?: { score?: string; comment?: string }
  tags?: string[]
  extra?: Record<string, unknown>
}

export interface DocumentInfo {
  id: string
  product_id: string
  kind: string
  title: string
  filename: string
  content_type: string
  size: number
  sha256: string
  source_url: string | null
  uploaded_by: string
  uploaded_at: string
}

export interface Valuation {
  id: string
  product_id: string
  valued_at: string
  fair_value_pct: number
  issue_price_pct: number
  margin_pct: number
  margin_pa: number | null
  model: string | null
  inputs: Record<string, unknown>
  comment: string | null
  created_by: string
  created_at: string
}

export interface ProductDetail extends Omit<ProductListItem, 'document_count' | 'last_margin_pct' | 'last_margin_pa'> {
  data: Card
  version: number
  created_by: string
  updated_by: string
  deleted_at: string | null
  deleted_by: string | null
  last_import_id: string | null
  last_import: { id: string; created_at: string; created_by: string; source: string | null; filename: string | null } | null
  documents: DocumentInfo[]
  valuations: Valuation[]
  revision_count: number
  similar: ProductListItem[]
}

export interface Revision {
  version: number
  action: string
  changes: Record<string, { old: unknown; new: unknown }> | null
  import_id: string | null
  changed_by: string
  changed_at: string
}

export interface FacetValue {
  value: string | number
  count: number
  name?: string
}
export interface Facets {
  issuer_group: FacetValue[]
  product_type: FacetValue[]
  asset_class: FacetValue[]
  status: FacetValue[]
  protection_type: FacetValue[]
  investor_access: FacetValue[]
  currency: FacetValue[]
  legal_form: FacetValue[]
  risk_rating: FacetValue[]
  underlying: FacetValue[]
  tag: FacetValue[]
  ranges: { yield: [number | null, number | null]; tenor: [number | null, number | null]; placement: [string | null, string | null] }
}

export interface Box {
  n: number
  min: number
  q1: number
  median: number
  q3: number
  max: number
  mean: number
}

export interface Dashboard {
  as_of: string
  kpi: {
    total: number
    active: number
    new_30d: number
    planned: number
    issuers: number
    median_yield_active: number | null
    median_tenor_active: number | null
    full_protection_share: number | null
    qualified_share: number | null
    median_margin_pa: number | null
    valued: number
  }
  by_type: Array<{
    code: string
    title: string
    short: string
    count: number
    active: number
    share: number
    median_yield: number | null
    median_tenor: number | null
    issuers: Record<string, number>
  }>
  issuer_type: { issuers: string[]; types: Array<{ code: string; short: string }>; matrix: number[][] }
  trend: {
    months: string[]
    by_type: Array<{ code: string; short: string; counts: number[] }>
    by_issuer: Array<{ issuer: string; counts: number[] }>
    median_yield: Array<number | null>
    median_yield_by_type: Array<{ code: string; short: string; values: Array<number | null> }>
    undated: number
  }
  yield_by_type: Array<{ code: string; short: string; box: Box }>
  yield_by_issuer: Array<{ issuer: string; box: Box }>
  yield_scatter: Array<{
    id: string
    label: string
    issuer_group: string
    product_type: string
    tenor: number
    yield: number
    protection: string
    active: boolean
  }>
  yield_distribution: Array<{ bucket: string; count: number }>
  asset_classes: Array<{ value: string; title: string; count: number }>
  top_underlyings: Array<{ code: string; name: string; kind: string | null; count: number; issuers: string[]; median_yield: number | null }>
  protection: Array<{ value: string; title: string; count: number }>
  access: Array<{ value: string; title: string; count: number }>
  currency: Array<{ value: string | null; title: string; count: number }>
  status: Array<{ value: string; title: string; count: number }>
  risk: Array<{ value: number | null; count: number }>
  tenor: Array<{ bucket: string; count: number }>
  margins_by_issuer: Array<{ issuer: string; median_margin_pa: number | null; median_margin_pct: number | null; valued: number }>
  latest: Array<{
    id: string
    label: string
    issuer_group: string
    series: string
    name: string | null
    product_type: string
    placement_date: string | null
    tenor: number | null
    yield: number | null
    protection: string
    status: string
    underlying_codes: string[]
  }>
}

export interface UnderlyingStat {
  code: string
  name: string
  kind: string | null
  kind_title: string | null
  isin: string | null
  count: number
  active: number
  issuers: Record<string, number>
  types: Record<string, number>
  asset_classes: Record<string, number>
  median_yield: number | null
  max_yield: number | null
  last_placement: string | null
}

export interface ProductType {
  code: string
  num: number
  title: string
  short: string
  description: string
  identify: string
  risks: string
}

export interface Reference {
  product_types: ProductType[]
  asset_classes: Array<{ code: string; title: string }>
  statuses: Array<{ code: string; title: string }>
  protection_types: Array<{ code: string; title: string }>
  investor_access: Array<{ code: string; title: string }>
  legal_forms: Array<{ code: string; title: string }>
  yield_methods: Array<{ code: string; title: string }>
  underlying_kinds: Array<{ code: string; title: string }>
  document_kinds: Array<{ code: string; title: string }>
  link_kinds: Array<{ code: string; title: string }>
  currencies: Array<{ code: string; title: string }>
  known_underlyings: Array<{ code: string; name: string; kind: string; isin: string | null }>
}

export const api = {
  reference: () => http().get<Reference>(`${BASE}/reference`),
  dashboard: (q: Query) => http().get<Dashboard>(`${BASE}/dashboard`, q),
  products: (q: Query) => http().get<Page<ProductListItem>>(`${BASE}/products`, q),
  facets: () => http().get<Facets>(`${BASE}/products/facets`),
  product: (id: string) => http().get<ProductDetail>(`${BASE}/products/${id}`),
  revisions: (id: string) => http().get<Revision[]>(`${BASE}/products/${id}/revisions`),
  revision: (id: string, version: number) => http().get<{ data: Card }>(`${BASE}/products/${id}/revisions/${version}`),
  editAnalyst: (id: string, body: { score?: string | null; comment?: string | null; tags?: string[] }) =>
    http().patch<ProductDetail>(`${BASE}/products/${id}/analyst`, body),
  deleteProduct: (id: string) => http().del<void>(`${BASE}/products/${id}`),
  restoreProduct: (id: string) => http().post<ProductDetail>(`${BASE}/products/${id}/restore`),
  underlyings: (q: Query) => http().get<UnderlyingStat[]>(`${BASE}/underlyings`, q),
  addValuation: (id: string, body: Record<string, unknown>) => http().post<Valuation>(`${BASE}/products/${id}/valuations`, body),
  deleteValuation: (id: string) => http().del<void>(`${BASE}/valuations/${id}`),
  uploadDocument: (id: string, form: FormData) => http().upload<DocumentInfo>(`${BASE}/products/${id}/documents`, form),
  deleteDocument: (id: string) => http().del<void>(`${BASE}/documents/${id}`),
  openDocument: (doc: DocumentInfo) =>
    doc.content_type === 'application/pdf' || doc.content_type.startsWith('image/')
      ? openFile(`${BASE}/documents/${doc.id}/download?inline=true`)
      : downloadFile(`${BASE}/documents/${doc.id}/download`),
  exportXlsx: (q: Query) => {
    const params = new URLSearchParams()
    for (const [k, v] of Object.entries(q)) {
      if (v === undefined || v === null || v === '') continue
      if (Array.isArray(v)) v.forEach((x) => params.append(k, String(x)))
      else params.append(k, String(v))
    }
    return downloadFile(`${BASE}/products/export.xlsx?${params.toString()}`)
  },
}
