import { shallowRef } from 'vue'

import type { Domain, Http } from './index'

export interface Organization {
  name: string
  count: number
  color: string | null
}

// Preserve existing issuer defaults. All other colors, including those after the
// eighth issuer, are stable across imports, filters and sessions.
const defaults = new Map([['АТОН', '#257DE0'], ['БКС', '#F47230'], ['ВТБ', '#00B894'], ['Сбер', '#F2A600']])

export function automaticColor(domain: Domain, name: string): string {
  const known = domain === 'catalog' && defaults.get(name)
  if (known) return known
  let hash = 0
  for (const ch of name) hash = (Math.imul(hash, 31) + ch.codePointAt(0)!) >>> 0
  // HSL wheel at a moderate lightness, converted to the same HEX format as the picker.
  const hue = (hash * 137.508) % 360
  const channel = (n: number) => {
    const k = (n + hue / 30) % 12
    const value = 0.44 - 0.29 * Math.max(-1, Math.min(k - 3, 9 - k, 1))
    return Math.round(255 * value).toString(16).padStart(2, '0')
  }
  return ('#' + channel(0) + channel(8) + channel(4)).toUpperCase()
}

export function parseHex(input: string): string | null {
  const hex = input.trim().replace(/^#/, '')
  return /^[0-9a-f]{6}$/i.test(hex) ? '#' + hex.toUpperCase() : null
}

function rgb(hex: string) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
}

export function similar(a: string, b: string) {
  const other = rgb(b)
  return Math.hypot(...rgb(a).map((v, i) => v - other[i])) < 45
}

export function luminance(hex: string) {
  const [r, g, b] = rgb(hex).map((n) => n / 255).map((c) => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function createPalette(domain: Domain) {
  const url = '/api/' + domain + '/organization-colors'
  const colors = shallowRef(new Map<string, string>())
  let pending: Promise<Organization[]> | null = null

  function publish(rows: Organization[]) {
    colors.value = new Map(rows.map((row) => [row.name, row.color ?? automaticColor(domain, row.name)]))
    return rows
  }

  function load(http: Http) {
    if (!pending) {
      pending = http.get<Organization[]>(url).then(publish).finally(() => { pending = null })
    }
    return pending
  }

  async function save(http: Http, changes: Map<string, string | null>) {
    // An earlier read must not overwrite the newly saved palette.
    await pending?.catch(() => {})
    return publish(await http.patch<Organization[]>(url, { changes: Object.fromEntries(changes) }))
  }

  const color = (name: string) => colors.value.get(name) ?? automaticColor(domain, name)
  return { load, save, color }
}

export const palettes = { catalog: createPalette('catalog'), funds: createPalette('funds') }
