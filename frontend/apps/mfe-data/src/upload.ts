import type { Domain } from '@spm/platform'

export const sources = {
  catalog: { format: 'spm.products.v1', collection: 'products', workbook: 'Монитор внешних полок', id: 'product_id' },
  funds: { format: 'pfm.funds.v1', collection: 'funds', workbook: 'Монитор ОПИФ / БПИФ', id: 'fund_id' },
} as const

export type Envelope = ({
  format: 'spm.products.v1'
  products: Array<Record<string, unknown>>
} | {
  format: 'pfm.funds.v1'
  funds: Array<Record<string, unknown>>
}) & {
  source?: string | null
  as_of?: string | null
  mode?: 'upsert' | 'merge'
}

export function normalize(raw: any, current: Domain): { domain: Domain; envelope: Envelope } {
  const wrapped = raw?.products !== undefined || raw?.funds !== undefined
  if (wrapped && raw.products !== undefined && raw.funds !== undefined) {
    throw new Error('Разделите фонды и выпуски на два файла')
  }
  const collection = raw?.funds !== undefined ? 'funds' : 'products'
  const rows = wrapped ? raw[collection] : Array.isArray(raw) ? raw : [raw]
  if (!Array.isArray(rows) || !rows.length || (!wrapped && !Array.isArray(raw) && !raw?.key
    && !raw?.issuer_group && !raw?.management_company && !raw?.investfunds_id)) {
    throw new Error('Нужна карточка или непустой список products или funds')
  }

  const hasFunds = raw?.funds !== undefined || rows.some((row) => row?.management_company || row?.investfunds_id)
  const hasProducts = raw?.products !== undefined || rows.some((row) => row?.issuer_group)
  if (hasFunds && hasProducts) throw new Error('Разделите фонды и выпуски на два файла')
  const domain = hasFunds ? 'funds' : hasProducts ? 'catalog' : current
  const source = sources[domain]
  if (raw?.format && raw.format !== source.format) throw new Error('Формат файла не соответствует списку ' + source.collection)
  const data = wrapped ? raw : { [source.collection]: rows }
  const envelope: Envelope = { ...data, format: source.format }
  if (domain === 'funds') envelope.mode ??= 'merge'
  return { domain, envelope }
}

type Transfer = { envelope: Envelope; name: string | null; domain: Domain }
let transfer: Transfer | null = null

export function takeTransfer(domain: Domain) {
  const result = transfer?.domain === domain ? transfer : null
  transfer = null
  return result
}

export function sendTransfer(value: Transfer | null) {
  transfer = value
}
