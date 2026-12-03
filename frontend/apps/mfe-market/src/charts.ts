/**
 * Chart theme. Colors follow the data-viz reference palette (validated for CVD separation on a white
 * surface): categorical slots in a FIXED order, color bound to the entity (issuer), never to its rank.
 */
export const INK = '#191919'
export const INK_2 = '#666666'
export const GRID = '#e7e7e7'
export const AXIS = '#c2c2c2'
export const SURFACE = '#ffffff'

export const SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
export const SEQUENTIAL = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']
export const OTHER = '#9e9e9e'
// different marker shapes per issuer: identity never relies on color alone in scatter plots
export const SYMBOLS = ['circle', 'rect', 'triangle', 'diamond', 'pin', 'roundRect', 'arrow', 'emptyCircle']

/** Stable issuer → slot mapping: the known groups first (alphabetical), new ones get the next free slot. */
const KNOWN_ISSUERS = ['АТОН', 'БКС', 'ВТБ', 'Сбер']
const assigned = new Map<string, number>(KNOWN_ISSUERS.map((g, i) => [g, i]))

export function issuerSlot(issuer: string): number {
  if (!assigned.has(issuer)) assigned.set(issuer, assigned.size)
  return assigned.get(issuer)!
}

export function issuerColor(issuer: string): string {
  const slot = issuerSlot(issuer)
  return slot < SERIES.length ? SERIES[slot] : OTHER
}

export function issuerSymbol(issuer: string): string {
  return SYMBOLS[issuerSlot(issuer) % SYMBOLS.length]
}

export const textStyle = { color: INK_2, fontFamily: 'Inter, "Segoe UI", Roboto, Arial, sans-serif', fontSize: 12 }

export const tooltipBase = {
  backgroundColor: '#ffffff',
  borderColor: 'rgba(11,11,11,0.10)',
  borderWidth: 1,
  textStyle: { color: INK, fontSize: 12 },
  extraCssText: 'box-shadow: 0 4px 16px rgba(0,0,0,.08); border-radius: 6px;',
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

/** 4px rounded data end for bars (anchored to the baseline). */
export function barEnd(horizontal: boolean) {
  return horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]
}
