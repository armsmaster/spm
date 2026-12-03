<template>
  <div>
    <div class="page-toolbar">
      <el-input v-model="search" clearable placeholder="Код или название актива" style="width: 260px" :prefix-icon="Search" />
      <el-select v-model="kind" clearable placeholder="Вид актива" style="width: 200px">
        <el-option v-for="k in kinds" :key="k.code" :label="k.title" :value="k.code" />
      </el-select>
      <el-radio-group v-model="active" @change="load">
        <el-radio-button value="true">В действующих</el-radio-button>
        <el-radio-button value="">Во всех</el-radio-button>
      </el-radio-group>
      <div class="spacer" />
      <span class="muted">Активов: {{ filtered.length }}</span>
    </div>
    <el-table v-loading="loading" :data="filtered" size="small" border stripe @row-click="open" class="clickable" :default-sort="{ prop: 'count', order: 'descending' }">
      <el-table-column prop="code" label="Код" width="120" sortable>
        <template #default="{ row }"><b class="mono">{{ row.code }}</b></template>
      </el-table-column>
      <el-table-column prop="name" label="Актив" min-width="200" sortable />
      <el-table-column prop="kind_title" label="Вид" width="150" sortable />
      <el-table-column prop="count" label="Выпусков" width="100" align="right" sortable />
      <el-table-column prop="active" label="Действующих" width="116" align="right" sortable />
      <el-table-column label="Эмитенты" min-width="200">
        <template #default="{ row }">
          <span v-for="(n, g) in row.issuers" :key="g" class="issuer"><span class="dot" :style="{ background: issuerColor(String(g)) }" />{{ g }} {{ n }}</span>
        </template>
      </el-table-column>
      <el-table-column label="Виды продуктов" min-width="220">
        <template #default="{ row }">
          <span class="muted">{{ Object.entries(row.types).sort((a: any, b: any) => b[1] - a[1]).map(([t, n]) => `${typeShort(t)} ${n}`).join(' · ') }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="median_yield" label="Медиана дохода" width="128" align="right" sortable>
        <template #default="{ row }">{{ pct(row.median_yield) }}</template>
      </el-table-column>
      <el-table-column prop="max_yield" label="Макс." width="80" align="right" sortable>
        <template #default="{ row }">{{ pct(row.max_yield) }}</template>
      </el-table-column>
      <el-table-column prop="last_placement" label="Последнее размещение" width="120" sortable>
        <template #default="{ row }">{{ formatDate(row.last_placement) }}</template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { api, type UnderlyingStat } from '../api'
import { issuerColor } from '../charts'
import { formatDate, pct } from '../format'
import { loadReference, typeShort, useReference } from '../ref'

const router = useRouter()
const reference = useReference()
const items = ref<UnderlyingStat[]>([])
const loading = ref(false)
const search = ref('')
const kind = ref('')
const active = ref<'' | 'true'>('true')

const kinds = computed(() => reference.ref?.underlying_kinds ?? [])
const filtered = computed(() => {
  const q = search.value.trim().toLowerCase()
  return items.value.filter(
    (u) => (!kind.value || u.kind === kind.value) && (!q || u.code.toLowerCase().includes(q) || u.name.toLowerCase().includes(q)),
  )
})

async function load() {
  loading.value = true
  try {
    await loadReference()
    items.value = await api.underlyings(active.value ? { active: 'true' } : {})
  } finally {
    loading.value = false
  }
}
onMounted(load)

function open(row: UnderlyingStat) {
  router.push({ path: '/market/products', query: { underlying: row.code, ...(active.value ? { active: 'true' } : {}) } })
}
</script>

<style scoped>
.clickable :deep(tr) {
  cursor: pointer;
}
.issuer {
  margin-right: 10px;
  white-space: nowrap;
}
.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 4px;
}
</style>
