<template>
  <el-card shadow="never" class="chart-card">
    <template #header>
      <div class="cc-head">
        <div>
          <div class="cc-title">{{ title }}</div>
          <div v-if="subtitle" class="cc-sub">{{ subtitle }}</div>
        </div>
        <div class="cc-actions">
          <slot name="actions" />
          <el-tooltip v-if="table" :content="asTable ? 'Показать график' : 'Показать таблицей'" placement="top">
            <el-button text circle size="small" @click="asTable = !asTable">
              <el-icon><component :is="asTable ? 'TrendCharts' : 'Grid'" /></el-icon>
            </el-button>
          </el-tooltip>
        </div>
      </div>
    </template>
    <div v-if="empty" class="cc-empty">Нет данных для выбранных фильтров</div>
    <el-table v-else-if="asTable && table" :data="tableRows" size="small" max-height="320" border>
      <el-table-column v-for="(c, i) in table.columns" :key="i" :prop="String(i)" :label="c" :align="i ? 'right' : 'left'" />
    </el-table>
    <slot v-else />
  </el-card>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  title: string
  subtitle?: string
  empty?: boolean
  table?: { columns: string[]; rows: Array<Array<string | number | null>> }
}>()
const asTable = ref(false)
const tableRows = computed(() =>
  (props.table?.rows ?? []).map((r) => Object.fromEntries(r.map((v, i) => [String(i), v ?? '—']))),
)
</script>

<style scoped>
.chart-card {
  height: 100%;
}
.chart-card :deep(.el-card__header) {
  padding: 12px 16px;
}
.chart-card :deep(.el-card__body) {
  padding: 8px 16px 12px;
}
.cc-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.cc-title {
  font-weight: 600;
  font-size: 14px;
  color: #191919;
}
.cc-sub {
  font-size: 12px;
  color: #666;
  margin-top: 2px;
}
.cc-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}
.cc-empty {
  height: 200px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #999;
  font-size: 13px;
}
</style>
