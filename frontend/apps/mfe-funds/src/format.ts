/** Number formats of the fund monitor: percent in percent, money in RUB mln (as in the import format). */
export { formatDate, formatDateTime } from '@spm/platform'

export const DASH = '–'

const ok = (v: number | null | undefined): v is number => v !== null && v !== undefined && !Number.isNaN(v)

export function num(v: number | null | undefined, digits = 0): string {
  if (!ok(v)) return DASH
  return v.toLocaleString('ru-RU', { minimumFractionDigits: 0, maximumFractionDigits: digits })
}

/** A number with a fixed count of decimals, so that a column reads evenly: 1,0 / 0,9 / 12,5. */
export function fixed(v: number | null | undefined, digits = 1): string {
  if (!ok(v)) return DASH
  const s = Math.abs(v).toLocaleString('ru-RU', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  return sign(v, digits, false) + s
}

/** «−» for values that stay negative after rounding (no «−0»); «+» on request for positive ones. */
function sign(v: number, digits: number, plus: boolean): string {
  if (Number(Math.abs(v).toFixed(digits)) === 0) return ''
  return v < 0 ? '−' : plus && v > 0 ? '+' : ''
}

/** Percent with fixed decimals: 15,80% / 2,40%. */
export function pct(v: number | null | undefined, digits = 2): string {
  return ok(v) ? `${fixed(v, digits)}%` : DASH
}

/** Percent with an explicit sign: +3,40% / −1,20%. */
export function spct(v: number | null | undefined, digits = 2): string {
  if (!ok(v)) return DASH
  return `${sign(v, digits, true)}${fixed(Math.abs(v), digits)}%`
}

/** Whole millions, but a decimal for amounts under 1 mln, so that a small outflow does not read as «0». */
const mlnDigits = (v: number, digits: number) => (digits === 0 && Math.abs(v) < 1 ? 1 : digits)

/** RUB mln as a table number: 47 217. */
export function mln(v: number | null | undefined, digits = 0): string {
  if (!ok(v)) return DASH
  const d = mlnDigits(v, digits)
  return `${sign(v, d, false)}${num(Math.abs(v), d)}`
}

/** Signed RUB mln: +1 234 / −567 / −0,3. */
export function smln(v: number | null | undefined, digits = 0): string {
  if (!ok(v)) return DASH
  const d = mlnDigits(v, digits)
  return `${sign(v, d, true)}${num(Math.abs(v), d)}`
}

/** Signed RUB mln shown in billions with one decimal: +200,6 / −64,3. */
export function sbln(v: number | null | undefined): string {
  if (!ok(v)) return DASH
  return `${sign(v / 1000, 1, true)}${fixed(Math.abs(v) / 1000, 1)}`
}

/** RUB mln in readable units: 512 млн, 47,2 млрд, 1,73 трлн руб. */
export function money(v: number | null | undefined, opts: { signed?: boolean; unit?: boolean } = {}): string {
  if (!ok(v)) return DASH
  const abs = Math.abs(v)
  const minus = v < 0 ? '−' : opts.signed && v > 0 ? '+' : ''
  const [value, unit, digits] = abs >= 1e6 ? [abs / 1e6, 'трлн', 2] : abs >= 1e3 ? [abs / 1e3, 'млрд', 1] : [abs, 'млн', 0]
  const shown = Number(value.toFixed(digits)) === 0 ? '' : minus
  return `${shown}${num(value, digits)} ${unit}${opts.unit === false ? '' : ' руб.'}`
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} КБ`
  return `${(bytes / 1024 / 1024).toFixed(1)} МБ`
}

/** CSS class for a signed value (inflow / outflow, gain / loss). */
export function signClass(v: number | null | undefined): string {
  return !ok(v) || v === 0 ? '' : v > 0 ? 'pos' : 'neg'
}
