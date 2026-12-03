import { Role, type MfeManifest } from '@spm/platform'

const manifest: MfeManifest = {
  name: 'data',
  title: 'Данные и API',
  basePath: '/data',
  routes: [
    { path: '', redirect: '/data/imports' },
    { path: 'upload', component: () => import('./pages/UploadPage.vue'), meta: { roles: [Role.Operator] } },
    { path: 'imports', component: () => import('./pages/ImportsPage.vue'), meta: { roles: [Role.Viewer] } },
    { path: 'imports/:id', component: () => import('./pages/ImportPage.vue'), meta: { roles: [Role.Viewer] } },
    { path: 'api', component: () => import('./pages/ApiPage.vue'), meta: { roles: [Role.Viewer] } },
    { path: 'tokens', component: () => import('./pages/TokensPage.vue'), meta: { roles: [Role.Viewer] } },
  ],
  menu: [
    { title: 'Загрузка выпусков', path: 'upload', icon: 'Upload', roles: [Role.Operator] },
    { title: 'История загрузок', path: 'imports', icon: 'Tickets', roles: [Role.Viewer] },
    { title: 'Формат и API', path: 'api', icon: 'Reading', roles: [Role.Viewer] },
    { title: 'Токены доступа', path: 'tokens', icon: 'Key', roles: [Role.Viewer] },
  ],
}

export default manifest
