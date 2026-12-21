/** Paths of the module (one place for links between pages). */
export const PATHS = {
  dashboard: '/funds',
  catalog: '/funds/catalog',
  fund: (id: string) => `/funds/catalog/${id}`,
  compare: '/funds/compare',
  companies: '/funds/companies',
  methodology: '/funds/methodology',
}
