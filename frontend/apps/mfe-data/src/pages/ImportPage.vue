<template>
  <div v-loading="loading">
    <el-button text @click="$router.push(api.path + '/imports')"><el-icon><ArrowLeft /></el-icon>&nbsp;История загрузок</el-button>
    <template v-if="imp">
      <el-card shadow="never" class="block">
        <div class="head">
          <div>
            <h3>{{ imp.filename || imp.source || 'Загрузка ' + imp.id.slice(0, 8) }}</h3>
            <div class="muted">
              {{ formatDateTime(imp.created_at) }} · {{ imp.created_by }} ·
              {{ imp.channel === 'api' ? 'через API' : 'через интерфейс' }} · режим {{ imp.mode === 'merge' ? 'слияния' : 'замены' }}
              <span v-if="imp.as_of"> · срез на {{ formatDate(imp.as_of) }}</span>
            </div>
          </div>
          <div class="head-actions">
            <el-tag :type="IMPORT_STATUS[imp.status].type" size="large">{{ IMPORT_STATUS[imp.status].label }}</el-tag>
            <el-button v-if="imp.task_run_id && isViewer" size="small" @click="$router.push({ path: '/admin/tasks', query: { task: imp.task_run_id } })">Фоновая задача</el-button>
            <el-button v-if="isOperator" size="small" @click="api.payload(imp.id)"><el-icon><Download /></el-icon>&nbsp;Исходный JSON</el-button>
          </div>
        </div>
        <div class="counts">
          <span>Карточек: <b>{{ imp.total }}</b></span>
          <span>новых: <b class="c-new">{{ imp.created }}</b></span>
          <span>изменено: <b class="c-upd">{{ imp.updated }}</b></span>
          <span>без изменений: <b>{{ imp.unchanged }}</b></span>
          <span>с ошибками: <b class="c-err">{{ imp.errors }}</b></span>
          <span v-if="imp.finished_at" class="muted">завершена {{ formatDateTime(imp.finished_at) }}</span>
        </div>
        <el-alert v-if="imp.error" type="error" :title="imp.error" :closable="false" show-icon class="mt" />
      </el-card>
      <el-card v-if="imp.items?.length" shadow="never">
        <ItemsTable :items="imp.items" />
      </el-card>
      <el-empty v-else-if="imp.status === 'queued' || imp.status === 'running'" description="Загрузка обрабатывается…" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { formatDate, formatDateTime, getPlatform, Role } from '@spm/platform'

import { useData, IMPORT_STATUS, type ImportInfo } from '../api'
import ItemsTable from '../components/ItemsTable.vue'

const route = useRoute()
const platform = getPlatform()
const api = useData()
const { isOperator } = api
const isViewer = platform.hasRole(Role.Viewer)
const imp = ref<ImportInfo | null>(null)
const loading = ref(false)
let disposed = false
let timer: ReturnType<typeof setTimeout> | undefined

async function load(silent = false) {
  if (!silent) loading.value = true
  try {
    imp.value = await api.get(route.params.id as string)
  } finally {
    loading.value = false
  }
  if (disposed) return
  clearTimeout(timer)
  if (imp.value && (imp.value.status === 'queued' || imp.value.status === 'running')) timer = setTimeout(() => load(true), 1500)
}
watch(() => route.params.id, (id) => id && load(), { immediate: true })
onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
})
</script>

<style scoped>
.block {
  margin: 8px 0 16px;
}
.head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}
.head h3 {
  margin: 0 0 4px;
}
.head-actions {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}
.counts {
  display: flex;
  gap: 20px;
  margin-top: 12px;
  font-size: 14px;
}
.c-new {
  color: #0a8a1d;
}
.c-upd {
  color: #1b64be;
}
.c-err {
  color: #c62828;
}
.mt {
  margin-top: 12px;
}
</style>
