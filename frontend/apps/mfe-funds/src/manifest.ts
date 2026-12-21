import { Role, type MfeManifest } from '@spm/platform'

const viewer = { roles: [Role.Viewer] }

const manifest: MfeManifest = {
  name: 'funds',
  title: 'Фонды',
  basePath: '/funds',
  routes: [
    { path: '', component: () => import('./pages/DashboardPage.vue'), meta: viewer },
    { path: 'catalog', component: () => import('./pages/CatalogPage.vue'), meta: viewer },
    { path: 'catalog/:id', component: () => import('./pages/FundPage.vue'), meta: viewer },
    { path: 'compare', component: () => import('./pages/ComparePage.vue'), meta: viewer },
    { path: 'companies', component: () => import('./pages/CompaniesPage.vue'), meta: viewer },
    { path: 'methodology', component: () => import('./pages/MethodologyPage.vue'), meta: viewer },
  ],
  menu: [
    { title: 'Обзор рынка', path: '', icon: 'DataAnalysis', roles: [Role.Viewer] },
    { title: 'Каталог фондов', path: 'catalog', icon: 'Grid', roles: [Role.Viewer] },
    { title: 'Сравнение', path: 'compare', icon: 'Files', roles: [Role.Viewer] },
    { title: 'Управляющие компании', path: 'companies', icon: 'OfficeBuilding', roles: [Role.Viewer] },
    { title: 'Как считаем', path: 'methodology', icon: 'Reading', roles: [Role.Viewer] },
  ],
}

export default manifest
