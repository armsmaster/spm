<template>
  <el-container class="shell">
    <el-aside width="272px" class="shell-aside">
      <router-link :to="home" class="brand">
        <img src="/favicon.svg" alt="" />
        <span class="brand-text">Монитор<small>инвестиционных продуктов</small></span>
      </router-link>
      <el-menu :default-active="activePath" router class="shell-menu">
        <el-menu-item-group v-for="m in sections" :key="m.name" :title="m.title">
          <el-menu-item v-for="item in m.items" :key="item.path" :index="item.path"
            :route="item.path === '/data/tokens' ? { path: item.path, query: { domain: active } } : item.path"
          >
            <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </el-menu-item>
        </el-menu-item-group>
      </el-menu>
      <div v-if="failures.length" class="remote-failures">
        <el-alert
          v-for="f in failures"
          :key="f.name"
          type="error"
          :closable="false"
          :title="`Модуль «${f.name}» недоступен`"
          show-icon
        />
      </div>
    </el-aside>
    <el-container>
      <el-header class="shell-header">
        <div class="workspace-switch" role="group" aria-label="Направление">
          <button
            v-for="id in available" :key="id" type="button"
            :aria-pressed="active === id" @click="switchDomain(id)"
          >{{ DOMAINS[id].title }}</button>
        </div>
        <div class="header-title">{{ currentTitle }}</div>
        <el-dropdown trigger="click">
          <span class="user">
            <el-avatar :size="28">{{ initials }}</el-avatar>
            <span class="user-name">{{ platform.user.name }}</span>
            <el-tag size="small" effect="plain">{{ roleTitle }}</el-tag>
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item disabled>{{ platform.user.username }} · {{ platform.user.email }}</el-dropdown-item>
              <el-dropdown-item v-if="hasData" divided @click="router.push('/data/tokens?domain=' + active)">
                <el-icon><Key /></el-icon>Токены доступа (API)
              </el-dropdown-item>
              <el-dropdown-item divided @click="platform.logout()">Выйти</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="shell-main">
        <router-view :key="String(route.meta.domain ?? '')" />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, inject, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { DOMAINS, type Domain, canSee, getPlatform, ROLE_TITLES, Role, type MfeManifest } from '@spm/platform'

import type { RemoteFailure } from './remotes'

const platform = getPlatform()
const manifests = inject<MfeManifest[]>('manifests', [])
const failures = inject<RemoteFailure[]>('remoteFailures', [])
const route = useRoute()
const router = useRouter()
const hasData = manifests.some((m) => m.name === 'data')

const available = (Object.keys(DOMAINS) as Domain[]).filter((id) =>
  manifests.some((m) => m.name === DOMAINS[id].module),
)
const active = ref<Domain>(available[0] ?? 'catalog')
const home = computed(() => '/' + DOMAINS[active.value].module)
const last: Partial<Record<Domain, string>> = {}
watch(() => route.fullPath, () => {
  const id = available.find((k) =>
    route.path === '/' + DOMAINS[k].module || route.path.startsWith('/' + DOMAINS[k].module + '/'),
  )
  if (id) {
    active.value = id
    last[id] = route.fullPath
  } else if (route.meta.domain) {
    active.value = route.meta.domain as Domain
  } else if (route.path === '/data/tokens' && (route.query.domain === 'funds' || route.query.domain === 'catalog')) {
    active.value = route.query.domain
  }
}, { immediate: true })

function switchDomain(id: Domain) {
  if (id === active.value) return
  if (route.meta.domain) {
    const page = route.path.split('/')[3]
    if (page !== 'upload' || platform.canWrite(id)) {
      router.push('/data/' + id + '/' + page)
      return
    }
  }
  router.push(last[id] ?? '/' + DOMAINS[id].module)
}

const sections = computed(() =>
  manifests
    .filter((m) => !available.some((k) => DOMAINS[k].module === m.name) || m.name === DOMAINS[active.value].module)
    .map((m) => ({
      name: m.name,
      title: m.title,
      items: m.menu
        .filter((item) => (!item.domain || item.domain === active.value) && canSee(item, platform))
        .map((item) => ({ ...item, path: (m.basePath + '/' + item.path).replace(/\/+$/, '').replace(/\/+/g, '/') })),
    }))
    .filter((s) => s.items.length > 0),
)

const allItems = computed(() => sections.value.flatMap((s) => s.items))

const activePath = computed(() => {
  const candidates = allItems.value.filter((i) => route.path === i.path || route.path.startsWith(i.path + '/'))
  candidates.sort((a, b) => b.path.length - a.path.length)
  return candidates[0]?.path ?? route.path
})

const currentTitle = computed(() => allItems.value.find((i) => i.path === activePath.value)?.title ?? '')

const roleTitle = computed(() => {
  for (const r of [Role.Admin, Role.Operator, Role.Viewer]) if (platform.hasRole(r)) return ROLE_TITLES[r]
  return 'Нет роли'
})

const initials = computed(() =>
  platform.user.name
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase(),
)
</script>
