import { Role, type MfeManifest } from '@spm/platform'

const viewer = { roles: [Role.Viewer] }

const manifest: MfeManifest = {
  name: 'market',
  title: 'Структурные продукты',
  basePath: '/market',
  routes: [
    { path: '', component: () => import('./pages/DashboardPage.vue'), meta: viewer },
    { path: 'products', component: () => import('./pages/CatalogPage.vue'), meta: viewer },
    { path: 'products/:id', component: () => import('./pages/ProductPage.vue'), meta: viewer },
    { path: 'compare', component: () => import('./pages/ComparePage.vue'), meta: viewer },
    { path: 'underlyings', component: () => import('./pages/UnderlyingsPage.vue'), meta: viewer },
    { path: 'types', component: () => import('./pages/TypesPage.vue'), meta: viewer },
  ],
  menu: [
    { title: 'Обзор рынка', path: '', icon: 'DataAnalysis', roles: [Role.Viewer] },
    { title: 'Каталог выпусков', path: 'products', icon: 'Grid', roles: [Role.Viewer] },
    { title: 'Сравнение', path: 'compare', icon: 'Files', roles: [Role.Viewer] },
    { title: 'Базовые активы', path: 'underlyings', icon: 'Coin', roles: [Role.Viewer] },
    { title: 'Виды продуктов', path: 'types', icon: 'Collection', roles: [Role.Viewer] },
  ],
}

export default manifest
