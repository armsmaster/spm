import { downloadFile, getPlatform } from '@spm/platform'

const CATALOG = '/api/catalog'
const ADMIN = '/api/admin'
const http = () => getPlatform().http

export type Query = Record<string, string | number | boolean | null | undefined | Array<string | number>>

export interface Envelope {
  format: 'spm.products.v1'
  source?: string | null
  as_of?: string | null
  mode?: 'upsert' | 'merge'
  products: Array<Record<string, any>>
}

export interface ItemResult {
  index: number
  key: string | null
  series: string | null
  action: 'create' | 'update' | 'unchanged' | 'error'
  product_id: string | null
  errors: Array<{ loc: string; msg: string; input?: unknown }>
  changes: Record<string, { old: unknown; new: unknown }> | null
}

export interface Preview {
  total: number
  created: number
  updated: number
  unchanged: number
  errors: number
  items: ItemResult[]
}

export type ImportStatus = 'queued' | 'running' | 'succeeded' | 'partial' | 'failed'

export interface ImportInfo {
  id: string
  created_at: string
  created_by: string
  channel: 'ui' | 'api'
  filename: string | null
  source: string | null
  as_of: string | null
  mode: string
  status: ImportStatus
  task_run_id: string | null
  total: number
  created: number
  updated: number
  unchanged: number
  errors: number
  finished_at: string | null
  error: string | null
  items?: ItemResult[] | null
}

export interface FormatInfo {
  format: string
  rules: string[]
  example: Envelope
  envelope_schema: Record<string, unknown>
  product_schema: Record<string, unknown>
}

export interface TokenInfo {
  id: string
  name: string
  prefix: string
  scope: 'read' | 'write'
  user_id: string
  username: string
  created_at: string
  expires_at: string | null
  last_used_at: string | null
  revoked_at: string | null
  revoked_by: string | null
  status: 'active' | 'expired' | 'revoked'
}

export const api = {
  format: () => http().get<FormatInfo>(`${CATALOG}/imports/format`),
  preview: (body: Envelope) => http().post<Preview>(`${CATALOG}/imports/preview`, body),
  create: (body: Envelope, filename: string | null, wait = 20) =>
    http().post<ImportInfo>(`${CATALOG}/imports?wait=${wait}${filename ? `&filename=${encodeURIComponent(filename)}` : ''}`, body),
  list: (q: Query) => http().get<{ items: ImportInfo[]; total: number }>(`${CATALOG}/imports`, q),
  get: (id: string) => http().get<ImportInfo>(`${CATALOG}/imports/${id}`),
  payload: (id: string) => downloadFile(`${CATALOG}/imports/${id}/payload`),
  convertExcel: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return http().upload<{ envelope: Envelope; warnings: string[] }>(`${CATALOG}/imports/convert-excel`, form)
  },
  tokens: {
    list: (all = false, includeInactive = false) => http().get<TokenInfo[]>(`${ADMIN}/tokens`, { all, include_inactive: includeInactive }),
    create: (body: { name: string; scope: 'read' | 'write'; expires_in_days: number | null }) =>
      http().post<{ token: string; info: TokenInfo }>(`${ADMIN}/tokens`, body),
    revoke: (id: string) => http().del<TokenInfo>(`${ADMIN}/tokens/${id}`),
  },
}

export const IMPORT_STATUS: Record<ImportStatus, { label: string; type: 'info' | 'primary' | 'success' | 'warning' | 'danger' }> = {
  queued: { label: 'В очереди', type: 'info' },
  running: { label: 'Обрабатывается', type: 'primary' },
  succeeded: { label: 'Успешно', type: 'success' },
  partial: { label: 'Частично', type: 'warning' },
  failed: { label: 'Ошибка', type: 'danger' },
}

export const ACTIONS: Record<ItemResult['action'], { label: string; type: 'success' | 'primary' | 'info' | 'danger' }> = {
  create: { label: 'новый', type: 'success' },
  update: { label: 'изменён', type: 'primary' },
  unchanged: { label: 'без изменений', type: 'info' },
  error: { label: 'ошибка', type: 'danger' },
}
