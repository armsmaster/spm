import { reactive, watch } from 'vue'

export const COMPARE_MAX = 6

export function createComparison(key: string) {
  function load(): string[] {
    try {
      const v = JSON.parse(localStorage.getItem(key) || '[]')
      return Array.isArray(v) ? v.slice(0, COMPARE_MAX) : []
    } catch {
      return []
    }
  }

  const compare = reactive({ ids: load() })
  watch(
    () => [...compare.ids],
    (ids) => localStorage.setItem(key, JSON.stringify(ids)),
  )

  function inCompare(id: string): boolean {
    return compare.ids.includes(id)
  }

  /** Returns false when the list is full. */
  function toggleCompare(id: string): boolean {
    const i = compare.ids.indexOf(id)
    if (i >= 0) {
      compare.ids.splice(i, 1)
      return true
    }
    if (compare.ids.length >= COMPARE_MAX) return false
    compare.ids.push(id)
    return true
  }

  return { compare, inCompare, toggleCompare }
}
