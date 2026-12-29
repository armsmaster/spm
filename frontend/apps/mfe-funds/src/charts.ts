/**
 * Chart theme (data-viz reference palette, the same as in Монитор СП).
 * Asset classes are the categorical identity of the monitor: each class keeps its slot on every chart,
 * whatever the filters (color follows the entity, never its rank). Net flows and other signed values
 * use the diverging pair blue (+) / red (−) around a gray midpoint.
 */
import { palettes } from '@spm/platform/src/organizationColors'

export const companyColor = palettes.funds.color
export const INK = '#191919'
export const INK_2 = '#666666'
export const GRID = '#e7e7e7'
export const AXIS = '#c2c2c2'
export const SURFACE = '#ffffff'
export const MUTED = '#c2c2c2'

export const SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
export const SEQUENTIAL = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']
export const OTHER = '#9e9e9e'
export const POSITIVE = '#257de0'
export const NEGATIVE = '#ec4647'
export const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'roundRect', 'arrow', 'emptyCircle']

/** Fixed class → slot (the order of the reference); classes past the eighth slot are «Other» gray. */
const CLASS_ORDER = [
  'money_market', 'bonds', 'equity', 'mixed', 'precious_metals', 'commodities', 'real_estate', 'mortgage',
]

export function classColor(code: string | null | undefined): string {
  const i = CLASS_ORDER.indexOf(code ?? '')
  return i >= 0 && i < SERIES.length ? SERIES[i] : OTHER
}

export function classSymbol(code: string | null | undefined): string {
  const i = CLASS_ORDER.indexOf(code ?? '')
  return SYMBOLS[(i >= 0 ? i : SYMBOLS.length - 1) % SYMBOLS.length]
}

/** Chart label of an asset class: the same names as in tables, shortened where a legend would overflow. */
const CLASS_SHORT: Record<string, string> = { precious_metals: 'Драгметаллы' }

export function className(code: string | null | undefined, title: string): string {
  return CLASS_SHORT[code ?? ''] ?? title
}

export function signColor(v: number | null | undefined): string {
  return (v ?? 0) < 0 ? NEGATIVE : POSITIVE
}

/** Escape text from the data (fund and company names come from uploads) before it goes into tooltip HTML. */
export function esc(v: unknown): string {
  return String(v ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]!)
}

export const textStyle = { color: INK_2, fontFamily: 'Inter, "Segoe UI", Roboto, Arial, sans-serif', fontSize: 12 }

export const tooltipBase = {
  backgroundColor: '#ffffff',
  borderColor: 'rgba(11,11,11,0.10)',
  borderWidth: 1,
  textStyle: { color: INK, fontSize: 12 },
  extraCssText: 'box-shadow: 0 4px 16px rgba(0,0,0,.08); border-radius: 6px;',
  confine: true,
}

export function valueAxis(extra: Record<string, unknown> = {}) {
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: INK_2, fontSize: 11 },
    splitLine: { lineStyle: { color: GRID } },
    nameTextStyle: { color: INK_2, fontSize: 11 },
    ...extra,
  }
}

export function categoryAxis(data: string[], extra: Record<string, unknown> = {}) {
  return {
    type: 'category',
    data,
    axisLine: { lineStyle: { color: AXIS } },
    axisTick: { show: false },
    axisLabel: { color: INK_2, fontSize: 11 },
    ...extra,
  }
}

export const legendBase = { top: 0, left: 0, icon: 'roundRect', itemWidth: 12, itemHeight: 12, textStyle: { color: INK_2, fontSize: 12 } }

/** 4px rounded data end for bars (anchored to the baseline); negative bars round the other end. */
export function barEnd(horizontal: boolean, negative = false) {
  if (horizontal) return negative ? [4, 0, 0, 4] : [0, 4, 4, 0]
  return negative ? [0, 0, 4, 4] : [4, 4, 0, 0]
}

/**
 * Quarter axis without rotated labels: «1 кв.» with the year under the first quarter of each year
 * (and under the first tick), «2 кв.» … for the rest. Other categories are shown as they are.
 */
export function quarterTick(value: string, index: number): string {
  const m = /^(\d) кв\. (\d{4})$/.exec(value)
  if (!m) return value
  return m[1] === '1' || index === 0 ? `${m[1]} кв.\n${m[2]}` : `${m[1]} кв.`
}

export const quarterAxisLabel = { color: INK_2, fontSize: 11, interval: 0, lineHeight: 14, formatter: quarterTick }

/**
 * Extra room on a value axis of signed horizontal bars, so that the label at the end of the longest
 * bar does not run into the category labels (negative side) or the card edge (positive side).
 */
export function signedGap(values: Array<number | null | undefined>): [string, string] {
  const neg = values.some((v) => (v ?? 0) < 0)
  const pos = values.some((v) => (v ?? 0) > 0)
  return [neg ? '24%' : '0%', pos ? '14%' : '0%']
}

/** Axis tick formatter for RUB mln in billions: 12 345 → «12,3». */
export function blnTick(v: number): string {
  const s = Math.abs(v / 1000).toLocaleString('ru-RU', { maximumFractionDigits: 1 })
  return v < 0 ? `−${s}` : s
}
