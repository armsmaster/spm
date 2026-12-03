/** Products picked for side-by-side comparison (kept in localStorage, max 6). */
import { reactive, watch } from 'vue'

const KEY = 'spm.compare'
const MAX = 6

function load(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || '[]')
    return Array.isArray(v) ? v.slice(0, MAX) : []
  } catch {
    return []
  }
}

export const compare = reactive({ ids: load() })
watch(
  () => [...compare.ids],
  (ids) => localStorage.setItem(KEY, JSON.stringify(ids)),
)

export function inCompare(id: string): boolean {
  return compare.ids.includes(id)
}

/** Returns false when the list is full. */
export function toggleCompare(id: string): boolean {
  const i = compare.ids.indexOf(id)
  if (i >= 0) {
    compare.ids.splice(i, 1)
    return true
  }
  if (compare.ids.length >= MAX) return false
  compare.ids.push(id)
  return true
}

export const COMPARE_MAX = MAX
