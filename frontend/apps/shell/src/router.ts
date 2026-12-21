import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { canSee, type Domain, type MfeManifest, type Platform, type Role } from '@spm/platform'

import Layout from './Layout.vue'
import ForbiddenPage from './pages/ForbiddenPage.vue'
import HomePage from './pages/HomePage.vue'
import NotFoundPage from './pages/NotFoundPage.vue'

export function buildRouter(manifests: MfeManifest[], platform: Platform) {
  // The market overview is the start page; without it (module unavailable) — the list of sections.
  const home: RouteRecordRaw = manifests.some((m) => m.name === 'market')
    ? { path: '', name: 'home', redirect: '/market' }
    : manifests.some((m) => m.name === 'funds')
      ? { path: '', name: 'home', redirect: '/funds' }
      : { path: '', name: 'home', component: HomePage }
  const children: RouteRecordRaw[] = [home, { path: 'sections', name: 'sections', component: HomePage }]
  for (const m of manifests) {
    children.push({ path: m.basePath.replace(/^\//, ''), children: m.routes })
  }
  children.push(
    { path: 'forbidden', name: 'forbidden', component: ForbiddenPage },
    { path: ':pathMatch(.*)*', name: 'not-found', component: NotFoundPage },
  )

  const router = createRouter({
    history: createWebHistory(),
    routes: [{ path: '/', component: Layout, children }],
  })

  // Every matched record with meta.roles requires at least one of those roles.
  router.beforeEach((to) => {
    const allowed = to.matched.every((record) => {
      const roles = record.meta.roles as Role[] | undefined
      return canSee({ roles, domain: record.meta.domain as Domain | undefined }, platform)
    })
    if (!allowed) return { name: 'forbidden' }
  })
  return router
}
