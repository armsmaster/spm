export { formatDate, formatDateTime } from '@spm/platform'

export function pct(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return `${v.toLocaleString('ru-RU', { minimumFractionDigits: 0, maximumFractionDigits: digits })}%`
}

export function num(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return v.toLocaleString('ru-RU', { minimumFractionDigits: 0, maximumFractionDigits: digits })
}

export function money(v: number | null | undefined, currency?: string | null): string {
  if (v === null || v === undefined) return '—'
  const abs = Math.abs(v)
  const [value, unit] = abs >= 1e9 ? [v / 1e9, ' млрд'] : abs >= 1e6 ? [v / 1e6, ' млн'] : abs >= 1e3 ? [v / 1e3, ' тыс.'] : [v, '']
  return `${value.toLocaleString('ru-RU', { maximumFractionDigits: unit ? 1 : 2 })}${unit} ${currency || ''}`.trim()
}

export function years(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  if (v < 1) return `${Math.round(v * 12)} мес.`
  return `${v.toLocaleString('ru-RU', { maximumFractionDigits: 1 })} г.`
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} КБ`
  return `${(bytes / 1024 / 1024).toFixed(1)} МБ`
}

const MONTHS = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
export function monthLabel(ym: string): string {
  const [y, m] = ym.split('-')
  return `${MONTHS[Number(m) - 1]} ${y.slice(2)}`
}
