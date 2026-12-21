<template>
  <div>
    <div class="page-toolbar">
      <el-radio-group v-model="filter" size="small">
        <el-radio-button value="">Все ({{ items.length }})</el-radio-button>
        <el-radio-button v-for="(m, a) in ACTIONS" :key="a" :value="a" :disabled="!count(a)">{{ m.label }} ({{ count(a) }})</el-radio-button>
      </el-radio-group>
    </div>
    <el-table :data="shown" size="small" border row-key="index" max-height="560">
      <el-table-column type="expand" width="36">
        <template #default="{ row }">
          <div class="expand">
            <ul v-if="row.errors.length" class="errors">
              <li v-for="(e, i) in row.errors" :key="i"><b class="mono">{{ e.loc }}</b>: {{ e.msg }}<span v-if="e.input !== undefined" class="muted"> (значение: {{ String(e.input) }})</span></li>
            </ul>
            <el-table v-if="row.changes" :data="changeRows(row)" size="small" border>
              <el-table-column prop="field" label="Поле" width="260"><template #default="{ row: c }"><span class="mono">{{ c.field }}</span></template></el-table-column>
              <el-table-column label="Было" min-width="200"><template #default="{ row: c }"><span class="old">{{ c.old }}</span></template></el-table-column>
              <el-table-column label="Станет / стало" min-width="200"><template #default="{ row: c }"><span class="new">{{ c.new }}</span></template></el-table-column>
            </el-table>
            <span v-if="!row.errors.length && !row.changes" class="muted">{{ row.action === 'create' ? 'Новая карточка' : 'Изменений нет' }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="№" width="60" align="right"><template #default="{ row }">{{ row.index + 1 }}</template></el-table-column>
      <el-table-column label="Результат" width="130">
        <template #default="{ row }"><el-tag size="small" :type="ACTIONS[row.action as keyof typeof ACTIONS].type">{{ ACTIONS[row.action as keyof typeof ACTIONS].label }}</el-tag></template>
      </el-table-column>
      <el-table-column label="Ключ" min-width="170"><template #default="{ row }"><span class="mono">{{ row.key || '—' }}</span></template></el-table-column>
      <el-table-column :prop="api.domain === 'funds' ? 'name' : 'series'" :label="api.domain === 'funds' ? 'Фонд' : 'Серия'" min-width="150" />
      <el-table-column label="Подробности" min-width="260">
        <template #default="{ row }">
          <span v-if="row.errors.length" class="err">{{ row.errors[0].loc }}: {{ row.errors[0].msg }}<span v-if="row.errors.length > 1"> и ещё {{ row.errors.length - 1 }}</span></span>
          <span v-else-if="row.changes" class="muted">изменено полей: {{ Object.keys(row.changes).length }}</span>
        </template>
      </el-table-column>
      <el-table-column width="90">
        <template #default="{ row }">
          <router-link v-if="row[api.config.id]" :to="api.listPath + '/' + row[api.config.id]">карточка</router-link>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

import { useData, ACTIONS, type ItemResult } from '../api'

const api = useData()
const props = defineProps<{ items: ItemResult[] }>()
const filter = ref<'' | ItemResult['action']>(props.items.some((i) => i.action === 'error') ? 'error' : '')

const count = (a: string) => props.items.filter((i) => i.action === a).length
const shown = computed(() => (filter.value ? props.items.filter((i) => i.action === filter.value) : props.items))

function fmt(v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
function changeRows(row: ItemResult) {
  return Object.entries(row.changes ?? {}).map(([field, c]) => ({ field, old: fmt(c.old), new: fmt(c.new) }))
}
</script>

<style scoped>
.expand {
  padding: 4px 16px 8px 48px;
}
.errors {
  margin: 0 0 8px;
  padding-left: 18px;
  font-size: 13px;
}
.err {
  color: #c62828;
}
.old {
  color: #a33;
  white-space: pre-line;
}
.new {
  color: #1b6b2a;
  white-space: pre-line;
}
</style>
