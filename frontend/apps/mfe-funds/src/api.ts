import { downloadFile, getPlatform, openFile } from '@spm/platform'

export const BASE = '/api/funds'
const http = () => getPlatform().http

export type Query = Record<string, string | number | boolean | null | undefined | Array<string | number>>

/** Figures of one fund for one period (percent in percent, money in RUB mln). */
export interface PeriodMetrics {
  from_first_price?: boolean
  code: string
  title: string
  start: string | null
  end: string | null
  partial: boolean
  nav_start_mln: number | null
  nav_end_mln: number | null
  flow_mln: number | null
  return_unit_pct: number | null
  payouts_pct: number | null
  return_total_pct: number | null
  payouts_mln: number | null
  profit_mln: number | null
}

export interface FundListItem {
  id: string
  key: string
  name: string
  management_company: string
  fund_type: string
  status: string
  investor_access: string
  asset_class: string
  management_style: string | null
  specialization: string | null
  payout_policy: string
  isin: string | null
  ticker: string | null
  investfunds_id: number | null
  as_of: string | null
  nav_mln: number | null
  nav_rank: number | null
  management_fee_pct: number | null
  ter_pct: number | null
  uk_link_status: string | null
  tags: string[]
  period: PeriodMetrics | null
  document_count: number
  created_at: string
  updated_at: string
}

export interface Totals {
  nav_mln: number | null
  flow_mln: number | null
  profit_mln: number | null
  payouts_mln: number | null
  avg_ter_pct: number | null
  avg_return_total_pct: number | null
  median_return_total_pct: number | null
  with_return: number
}

export interface FundPage {
  items: FundListItem[]
  total: number
  period: string | null
  totals: Totals | null
}

/** A period with figures in the database (for the period selector). */
export interface PeriodInfo {
  code: string
  kind: 'year' | 'quarter' | 'month' | 'trailing' | 'inception'
  count: number
  start: string | null
  end: string | null
  partial: boolean
  with_return: number
  with_flow: number
  title: string
}

export interface PeriodIn {
  from_first_price?: boolean
  start?: string
  end?: string
  partial?: boolean
  nav_start_mln?: number
  nav_end_mln?: number
  flow_mln?: number
  return_unit_pct?: number
  payouts_pct?: number
  return_total_pct?: number
  payouts_mln?: number
  profit_mln?: number
  source?: string
  note?: string
}

export interface Distribution {
  period?: string
  amount_per_unit?: number
  pct_of_price?: number
  units_mln?: number
  amount_mln?: number
  status?: string
  source?: string
  source_url?: string
  comment?: string
}

/** Normalized card (format pfm.funds.v1). Empty values are not stored. */
export interface Card {
  key: string
  name: string
  management_company: string
  management_company_full?: string
  fund_type: string
  status: string
  investor_access: string
  reg_number?: string
  investfunds_id?: number
  isin?: string
  ticker?: string
  inception_date?: string
  currency?: string
  min_investment?: number
  min_investment_text?: string
  classification: {
    asset_class: string
    specialization?: string
    geography?: string
    strategy?: string
    management_style?: string
    benchmark?: string
  }
  payouts?: { policy?: string; description?: string; source?: string }
  fees?: {
    management_pct?: number
    infrastructure_pct?: number
    other_pct?: number
    ter_pct?: number
    entry_fee_text?: string
    exit_fee_text?: string
    note?: string
  }
  snapshot?: { as_of?: string; nav_mln?: number; nav_rank?: number; nav_rank_universe?: string; unit_price?: number; unit_holders?: number }
  periods?: Record<string, PeriodIn>
  distributions?: Record<string, Distribution>
  links?: Array<{ kind: string; title?: string; url: string }>
  texts?: { description?: string; key_risks?: string }
  quality?: { uk_link_status?: string; sources?: string; gaps?: string; discrepancies?: string; comment?: string }
  analyst?: { score?: string; comment?: string }
  tags?: string[]
  extra?: Record<string, unknown>
}

export interface CardPeriod extends PeriodIn {
  code: string
  kind: PeriodInfo['kind']
  year: number | null
  quarter: number | null
  months: number | null
  title: string
}

export interface DocumentInfo {
  id: string
  fund_id: string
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

export interface Peers {
  period: string
  /** Funds of the class and type as a whole. */
  count: number
  /** Funds of the class that have the metric for the period – the denominator of each rank. */
  count_return: number
  count_flow: number
  count_nav: number
  count_ter: number
  median_return_total_pct: number | null
  median_ter_pct: number | null
  median_nav_mln: number | null
  flow_mln: number | null
  rank_return: number | null
  rank_nav: number | null
  rank_ter: number | null
  rank_flow: number | null
}

export interface FundDetail extends Omit<FundListItem, 'period' | 'document_count'> {
  data: Card
  version: number
  reg_number: string | null
  inception_date: string | null
  currency: string | null
  unit_price?: number | null
  infrastructure_fee_pct: number | null
  other_fee_pct: number | null
  geography: string | null
  created_by: string
  updated_by: string
  deleted_at: string | null
  deleted_by: string | null
  last_import_id: string | null
  last_import: { id: string; created_at: string; created_by: string; source: string | null; filename: string | null } | null
  periods: CardPeriod[]
  documents: DocumentInfo[]
  revision_count: number
  peers: Peers
  similar: FundListItem[]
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
}

export interface Facets {
  management_company: FacetValue[]
  fund_type: FacetValue[]
  asset_class: FacetValue[]
  status: FacetValue[]
  investor_access: FacetValue[]
  management_style: FacetValue[]
  payout_policy: FacetValue[]
  uk_link_status: FacetValue[]
  tag: FacetValue[]
  ranges: { nav: [number | null, number | null]; ter: [number | null, number | null]; as_of: [string | null, string | null] }
  periods: PeriodInfo[]
  default_period: string | null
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

export interface FundPoint {
  id: string
  name: string
  management_company: string
  asset_class: string
  nav_mln: number | null
  ter_pct: number | null
  payout_policy: string
  return_total_pct: number | null
  return_unit_pct: number | null
  flow_mln: number | null
  profit_mln: number | null
}

export interface GroupStats {
  funds: number
  nav_mln: number | null
  nav_share_pct: number | null
  flow_mln: number | null
  profit_mln: number | null
  avg_return_total_pct: number | null
  median_return_total_pct: number | null
  with_return: number
  avg_ter_pct: number | null
  median_ter_pct: number | null
  inflow_funds: number
  outflow_funds: number
}

export interface ClassSeries {
  code: string
  title: string
  values: Array<number | null>
}

export interface History {
  codes: string[]
  titles: string[]
  nav_by_class: ClassSeries[]
  flow_by_class: ClassSeries[]
  median_return_by_class: ClassSeries[]
  flow_total: Array<number | null>
  nav_total: Array<number | null>
  funds_with_data: number[]
  payouts_mln: Array<number | null>
}

export interface Dashboard {
  as_of: string | null
  as_of_counts: Array<{ date: string; funds: number }>
  period: (Partial<PeriodInfo> & { code: string; title?: string }) | null
  periods: PeriodInfo[]
  kpi: Omit<GroupStats, 'nav_share_pct'> & {
    companies: number
    negative_return_funds: number
    payout_funds: number
    payouts_mln: number | null
    top3: string[]
    top3_share_pct: number | null
  }
  by_class: Array<GroupStats & { code: string; title: string }>
  by_company: Array<GroupStats & { company: string; classes: Record<string, number | null> }>
  quarters: History
  years: History
  scatter: FundPoint[]
  return_box_by_class: Array<{ code: string; title: string; box: Box | null }>
  ter_box_by_class: Array<{ code: string; title: string; box: Box | null }>
  top_inflows: FundPoint[]
  top_outflows: FundPoint[]
  best: FundPoint[]
  worst: FundPoint[]
  nav_buckets: Array<{ bucket: string; count: number; nav_mln: number }>
  ter_buckets: Array<{ bucket: string; count: number }>
  fund_type: Array<{ value: string | null; title: string; count: number; nav_mln: number }>
  management_style: Array<{ value: string | null; title: string; count: number; nav_mln: number }>
  payout_policy: Array<{ value: string | null; title: string; count: number; nav_mln: number }>
}

export interface CompanyStats extends GroupStats {
  company: string
  classes: Array<{ code: string; title: string; funds: number; nav_mln: number | null }>
  payout_funds: number
  largest: FundPoint[]
  funds_list: FundPoint[]
}

export interface Companies {
  period: (Partial<PeriodInfo> & { code: string }) | null
  periods: PeriodInfo[]
  total_nav_mln: number | null
  items: CompanyStats[]
}

export interface RefItem {
  code: string
  title: string
}

export interface Reference {
  fund_types: Array<RefItem & { short: string }>
  asset_classes: Array<RefItem & { note: string | null }>
  statuses: RefItem[]
  investor_access: RefItem[]
  management_styles: RefItem[]
  payout_policies: RefItem[]
  uk_link_statuses: RefItem[]
  link_kinds: RefItem[]
  document_kinds: RefItem[]
  currencies: RefItem[]
  period_kinds: Record<string, string>
  methodology: Array<{ term: string; text: string }>
}

function exportQuery(q: Query): string {
  const params = new URLSearchParams()
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null || v === '') continue
    if (Array.isArray(v)) v.forEach((x) => params.append(k, String(x)))
    else params.append(k, String(v))
  }
  return params.toString()
}

export const api = {
  reference: () => http().get<Reference>(`${BASE}/reference`),
  dashboard: (q: Query) => http().get<Dashboard>(`${BASE}/dashboard`, q),
  companies: (q: Query) => http().get<Companies>(`${BASE}/companies`, q),
  periods: (q: Query) => http().get<{ items: PeriodInfo[]; default: string | null }>(`${BASE}/periods`, q),
  funds: (q: Query) => http().get<FundPage>(`${BASE}/funds`, q),
  facets: () => http().get<Facets>(`${BASE}/funds/facets`),
  fund: (id: string, period?: string | null) => http().get<FundDetail>(`${BASE}/funds/${id}`, period ? { period } : {}),
  revisions: (id: string) => http().get<Revision[]>(`${BASE}/funds/${id}/revisions`),
  revision: (id: string, version: number) => http().get<{ data: Card }>(`${BASE}/funds/${id}/revisions/${version}`),
  editAnalyst: (id: string, body: { score?: string | null; comment?: string | null; tags?: string[] }) =>
    http().patch<FundDetail>(`${BASE}/funds/${id}/analyst`, body),
  deleteFund: (id: string) => http().del<void>(`${BASE}/funds/${id}`),
  restoreFund: (id: string) => http().post<FundDetail>(`${BASE}/funds/${id}/restore`),
  uploadDocument: (id: string, form: FormData) => http().upload<DocumentInfo>(`${BASE}/funds/${id}/documents`, form),
  deleteDocument: (id: string) => http().del<void>(`${BASE}/documents/${id}`),
  openDocument: (doc: DocumentInfo) =>
    doc.content_type === 'application/pdf' || doc.content_type.startsWith('image/')
      ? openFile(`${BASE}/documents/${doc.id}/download?inline=true`)
      : downloadFile(`${BASE}/documents/${doc.id}/download`),
  exportXlsx: (q: Query) => downloadFile(`${BASE}/funds/export.xlsx?${exportQuery(q)}`),
}
