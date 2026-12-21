<template>
  <div class="period-select">
    <span class="ps-label">{{ label }}</span>
    <el-select
      :model-value="modelValue ?? undefined"
      class="ps"
      placeholder="Период"
      popper-class="pifm-period-popper"
      :disabled="!periods.length"
      @update:model-value="(v: string) => emit('update:modelValue', v)"
    >
      <el-option-group v-for="g in groups" :key="g.kind" :label="g.title">
        <el-option v-for="p in g.items" :key="p.code" :value="p.code" :label="p.title">
          <span :class="{ 'ps-sparse': sparse(p) }">{{ p.title }}</span>
          <span v-if="counts" class="ps-count" :class="{ 'ps-sparse-hint': sparse(p) }">{{ hint(p) }}</span>
        </el-option>
      </el-option-group>
    </el-select>
    <el-tag v-if="current && sparse(current)" type="warning" effect="plain" size="small" class="ps-tag">
      мало данных – фондов: {{ current.count }}
    </el-tag>
    <el-tooltip v-if="current" placement="bottom" :show-after="200">
      <template #content>
        <div>{{ current.title }}<span v-if="current.start || current.end">: {{ formatDate(current.start) }} – {{ formatDate(current.end) }}</span></div>
        <div v-if="counts">Фондов с показателями: {{ current.count }}; с доходностью: {{ current.with_return }}; с притоком: {{ current.with_flow }}</div>
        <div v-if="current.partial">Период ещё не закончился – показатели с начала периода до даты среза</div>
        <div v-if="sparse(current)">Показатели есть меньше чем у четверти фондов – медианы и места по этому периоду мало что говорят</div>
      </template>
      <el-icon class="ps-info"><InfoFilled /></el-icon>
    </el-tooltip>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

import type { PeriodInfo } from '../api'
import { formatDate } from '../format'

const props = withDefaults(defineProps<{ modelValue: string | null; periods: PeriodInfo[]; counts?: boolean; label?: string }>(), {
  counts: true,
  label: 'Период',
})
const emit = defineEmits<{ (e: 'update:modelValue', v: string): void }>()

const KIND_GROUPS: Array<{ kind: PeriodInfo['kind']; title: string; newestFirst: boolean }> = [
  { kind: 'trailing', title: 'Последние месяцы и годы', newestFirst: false },
  { kind: 'year', title: 'Календарные годы', newestFirst: true },
  { kind: 'quarter', title: 'Кварталы', newestFirst: true },
  { kind: 'month', title: 'Месяцы', newestFirst: true },
  { kind: 'inception', title: 'С начала работы', newestFirst: false },
]

const groups = computed(() =>
  KIND_GROUPS.map((g) => {
    const items = props.periods.filter((p) => p.kind === g.kind)
    return { ...g, items: g.newestFirst ? [...items].reverse() : items }
  }).filter((g) => g.items.length),
)

const current = computed(() => props.periods.find((p) => p.code === props.modelValue) ?? null)

// a period that only a few funds report (for example 1 month from one company's own table)
const maxCount = computed(() => Math.max(0, ...props.periods.map((p) => p.count)))
function sparse(p: PeriodInfo): boolean {
  return props.counts && p.count * 4 < maxCount.value
}

function hint(p: PeriodInfo): string {
  return sparse(p) ? `фондов: ${p.count} – мало данных` : `фондов: ${p.count}`
}
</script>

<style scoped>
.period-select {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.ps-label {
  font-size: 13px;
  color: #666;
}
.ps {
  width: 210px;
}
.ps-info {
  color: #999;
  cursor: help;
}
.ps-count {
  float: right;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-left: 16px;
}
.ps-sparse {
  color: var(--el-text-color-secondary);
}
.ps-sparse-hint {
  color: var(--el-color-warning-dark-2);
}
.ps-tag {
  margin-left: 2px;
}
</style>
