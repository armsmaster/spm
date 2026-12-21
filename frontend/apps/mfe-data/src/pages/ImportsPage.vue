<template>
  <div>
    <div class="page-toolbar">
      <el-select v-model="status" clearable placeholder="Статус" style="width: 170px" @change="reload">
        <el-option v-for="(m, s) in IMPORT_STATUS" :key="s" :label="m.label" :value="s" />
      </el-select>
      <el-button @click="reload"><el-icon><Refresh /></el-icon></el-button>
      <div class="spacer" />
      <el-button v-if="isOperator" type="primary" @click="$router.push(api.path + '/upload')"><el-icon><Upload /></el-icon>&nbsp;Новая загрузка</el-button>
    </div>
    <el-table v-loading="loading" :data="items" size="small" border stripe class="clickable" @row-click="(r: ImportInfo) => $router.push(`${api.path}/imports/${r.id}`)">
      <el-table-column label="Когда" width="160"><template #default="{ row }">{{ formatDateTime(row.created_at) }}</template></el-table-column>
      <el-table-column label="Кто" width="170">
        <template #default="{ row }">
          {{ row.created_by }}
          <el-tag size="small" :type="row.channel === 'api' ? 'warning' : 'info'" effect="plain">{{ row.channel === 'api' ? 'API' : 'UI' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Файл / источник" min-width="240">
        <template #default="{ row }">
          <div>{{ row.filename || row.source || '—' }}</div>
          <div v-if="row.filename && row.source" class="muted">{{ row.source }}</div>
        </template>
      </el-table-column>
      <el-table-column label="Режим" width="90"><template #default="{ row }">{{ row.mode === 'merge' ? 'слияние' : 'замена' }}</template></el-table-column>
      <el-table-column label="Статус" width="140">
        <template #default="{ row }"><el-tag size="small" :type="IMPORT_STATUS[row.status as ImportStatus].type">{{ IMPORT_STATUS[row.status as ImportStatus].label }}</el-tag></template>
      </el-table-column>
      <el-table-column label="Карточек" width="90" align="right" prop="total" />
      <el-table-column label="Новых" width="76" align="right" prop="created" />
      <el-table-column label="Изменено" width="90" align="right" prop="updated" />
      <el-table-column label="Без изм." width="84" align="right" prop="unchanged" />
      <el-table-column label="Ошибок" width="80" align="right">
        <template #default="{ row }"><span :class="{ err: row.errors }">{{ row.errors }}</span></template>
      </el-table-column>
    </el-table>
    <div class="pager">
      <span class="muted">Всего: {{ total }}</span>
      <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="prev, pager, next" background @current-change="load" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import { formatDateTime } from '@spm/platform'

import { useData, IMPORT_STATUS, type ImportInfo, type ImportStatus } from '../api'

const api = useData()
const { isOperator } = api
const items = ref<ImportInfo[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 50
const status = ref('')
const loading = ref(false)
let disposed = false
let timer: ReturnType<typeof setTimeout> | undefined

async function load(silent = false) {
  if (!silent) loading.value = true
  try {
    const res = await api.list({ status: status.value || undefined, limit: pageSize, offset: (page.value - 1) * pageSize })
    items.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
  if (disposed) return
  clearTimeout(timer)
  if (items.value.some((i) => i.status === 'queued' || i.status === 'running')) timer = setTimeout(() => load(true), 2000)
}
function reload() {
  page.value = 1
  load()
}
onMounted(load)
onBeforeUnmount(() => {
  disposed = true
  clearTimeout(timer)
})
</script>

<style scoped>
.clickable :deep(tr) {
  cursor: pointer;
}
.err {
  color: #c62828;
  font-weight: 600;
}
.pager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
}
</style>
