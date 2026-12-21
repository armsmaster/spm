import { DOMAINS, Role, type Domain, type MfeManifest } from '@spm/platform'

const domains = Object.keys(DOMAINS) as Domain[]
const viewer = [Role.Viewer]
const operator = [Role.Operator]

const manifest: MfeManifest = {
  name: 'data',
  title: 'Данные и API',
  basePath: '/data',
  routes: [
    { path: '', redirect: '/data/catalog/imports' },
    // Old links, including individual upload IDs, always refer to the structured products service.
    { path: 'upload', redirect: '/data/catalog/upload' },
    { path: 'imports', redirect: '/data/catalog/imports' },
    { path: 'imports/:id', redirect: (to) => '/data/catalog/imports/' + to.params.id },
    { path: 'api', redirect: '/data/catalog/api' },
    ...domains.flatMap((domain) => [
      { path: domain + '/upload', component: () => import('./pages/UploadPage.vue'), meta: { domain, roles: operator } },
      { path: domain + '/imports', component: () => import('./pages/ImportsPage.vue'), meta: { domain, roles: viewer } },
      { path: domain + '/imports/:id', component: () => import('./pages/ImportPage.vue'), meta: { domain, roles: viewer } },
      { path: domain + '/api', component: () => import('./pages/ApiPage.vue'), meta: { domain, roles: viewer } },
    ]),
    { path: 'tokens', component: () => import('./pages/TokensPage.vue'), meta: { roles: viewer } },
  ],
  menu: [
    ...domains.flatMap((domain) => [
      { title: domain === 'funds' ? 'Загрузка фондов' : 'Загрузка выпусков', path: domain + '/upload', icon: 'Upload', roles: operator, domain },
      { title: 'История загрузок', path: domain + '/imports', icon: 'Tickets', roles: viewer, domain },
      { title: 'Формат и API', path: domain + '/api', icon: 'Reading', roles: viewer, domain },
    ]),
    { title: 'Токены доступа', path: 'tokens', icon: 'Key', roles: viewer },
  ],
}

export default manifest
