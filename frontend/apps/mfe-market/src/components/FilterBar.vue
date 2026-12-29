<template>
  <div class="filter-bar">
    <el-input
      v-model="local.q"
      class="search"
      clearable
      placeholder="Поиск: серия, ISIN, актив, описание…"
      :prefix-icon="Search"
      @input="debouncedEmit"
      @clear="emitNow"
    />
    <el-radio-group v-model="local.active" @change="emitNow">
      <el-radio-button value="true">Действующие</el-radio-button>
      <el-radio-button value="">Все</el-radio-button>
      <el-radio-button value="false">Архив</el-radio-button>
    </el-radio-group>
    <el-select v-model="local.issuer_group" multiple collapse-tags clearable placeholder="Эмитент" class="sel" @change="emitNow">
      <el-option v-for="o in facets?.issuer_group ?? []" :key="String(o.value)" :label="`${o.value} (${o.count})`" :value="o.value">
        <span :style="{ color: issuerColor(String(o.value)) }" aria-hidden="true">●</span> {{ o.value }}
        <span class="opt-count">{{ o.count }}</span>
      </el-option>
    </el-select>
    <el-select
      v-model="local.product_type"
      multiple
      collapse-tags
      clearable
      placeholder="Вид продукта"
      class="sel wide"
      popper-class="spm-wide-popper"
      @change="emitNow"
    >
      <el-option
        v-for="t in reference.ref?.product_types ?? []"
        :key="t.code"
        :label="t.short"
        :value="t.code"
      >
        <span>{{ t.num }}. {{ t.title }}</span>
        <span class="opt-count">{{ countOf('product_type', t.code) }}</span>
      </el-option>
    </el-select>
    <el-select v-model="local.asset_class" multiple collapse-tags clearable placeholder="Класс актива" class="sel wide" @change="emitNow">
      <el-option v-for="a in reference.ref?.asset_classes ?? []" :key="a.code" :label="a.title" :value="a.code">
        <span>{{ a.title }}</span>
        <span class="opt-count">{{ countOf('asset_class', a.code) }}</span>
      </el-option>
    </el-select>
    <el-select
      v-model="local.underlying"
      multiple
      filterable
      collapse-tags
      clearable
      placeholder="Базовый актив"
      class="sel wide"
      @change="emitNow"
    >
      <el-option v-for="u in facets?.underlying ?? []" :key="String(u.value)" :label="`${u.value} · ${u.name}`" :value="u.value">
        <span>{{ u.value }} · {{ u.name }}</span>
        <span class="opt-count">{{ u.count }}</span>
      </el-option>
    </el-select>
    <el-popover placement="bottom-end" :width="460" trigger="click">
      <template #reference>
        <el-button :type="extraCount ? 'primary' : 'default'" plain>
          <el-icon><Filter /></el-icon>&nbsp;Ещё фильтры<span v-if="extraCount">&nbsp;({{ extraCount }})</span>
        </el-button>
      </template>
      <el-form label-position="top" size="small" class="more">
        <div class="row2">
          <el-form-item label="Защита капитала">
            <el-select v-model="local.protection_type" multiple collapse-tags clearable placeholder="любая" @change="emitNow">
              <el-option v-for="p in reference.ref?.protection_types ?? []" :key="p.code" :label="p.title" :value="p.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="Доступность">
            <el-select v-model="local.investor_access" multiple collapse-tags clearable placeholder="любая" @change="emitNow">
              <el-option v-for="p in reference.ref?.investor_access ?? []" :key="p.code" :label="p.title" :value="p.code" />
            </el-select>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="Ориентир дохода, % годовых">
            <div class="range">
              <el-input-number v-model="local.yield_min" :controls="false" placeholder="от" @change="emitNow" />
              <span>—</span>
              <el-input-number v-model="local.yield_max" :controls="false" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
          <el-form-item label="Срок, лет">
            <div class="range">
              <el-input-number v-model="local.tenor_min" :controls="false" :step="0.5" placeholder="от" @change="emitNow" />
              <span>—</span>
              <el-input-number v-model="local.tenor_max" :controls="false" :step="0.5" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
        </div>
        <el-form-item label="Начало размещения">
          <el-date-picker
            v-model="placement"
            type="daterange"
            value-format="YYYY-MM-DD"
            format="DD.MM.YYYY"
            start-placeholder="с"
            end-placeholder="по"
            unlink-panels
            @change="emitNow"
          />
        </el-form-item>
        <div class="row2">
          <el-form-item label="Статус">
            <el-select v-model="local.status" multiple collapse-tags clearable placeholder="любой" @change="emitNow">
              <el-option v-for="s in reference.ref?.statuses ?? []" :key="s.code" :label="s.title" :value="s.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="Валюта">
            <el-select v-model="local.currency" multiple collapse-tags clearable placeholder="любая" @change="emitNow">
              <el-option v-for="c in facets?.currency ?? []" :key="String(c.value)" :label="`${c.value} (${c.count})`" :value="c.value" />
            </el-select>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="Юридическая форма">
            <el-select v-model="local.legal_form" multiple collapse-tags clearable placeholder="любая" @change="emitNow">
              <el-option v-for="s in reference.ref?.legal_forms ?? []" :key="s.code" :label="s.title" :value="s.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="Риск-рейтинг (из 7)">
            <div class="range">
              <el-input-number v-model="local.risk_min" :min="1" :max="7" :controls="false" placeholder="от" @change="emitNow" />
              <span>—</span>
              <el-input-number v-model="local.risk_max" :min="1" :max="7" :controls="false" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
        </div>
        <div class="row3">
          <el-form-item label="Автоколл">
            <el-select v-model="local.autocall" clearable placeholder="не важно" @change="emitNow">
              <el-option label="есть" value="true" />
              <el-option label="нет" value="false" />
            </el-select>
          </el-form-item>
          <el-form-item label="Документы">
            <el-select v-model="local.has_documents" clearable placeholder="не важно" @change="emitNow">
              <el-option label="есть" value="true" />
              <el-option label="нет" value="false" />
            </el-select>
          </el-form-item>
          <el-form-item label="Наша оценка">
            <el-select v-model="local.has_valuation" clearable placeholder="не важно" @change="emitNow">
              <el-option label="есть" value="true" />
              <el-option label="нет" value="false" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item v-if="facets?.tag.length" label="Метки">
          <el-select v-model="local.tag" multiple collapse-tags clearable placeholder="любые" @change="emitNow">
            <el-option v-for="t in facets.tag" :key="String(t.value)" :label="`${t.value} (${t.count})`" :value="t.value" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-popover>
    <el-button v-if="totalCount" text type="primary" @click="reset">Сбросить</el-button>
    <div class="spacer" />
    <slot />
  </div>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'
import { computed, reactive, watch } from 'vue'

import type { Facets } from '../api'
import { issuerColor } from '../charts'
import { activeFilterCount, filtersFromQuery, type Filters } from '../filters'
import { useReference } from '../ref'

const props = defineProps<{ modelValue: Filters; facets: Facets | null; defaultActive?: '' | 'true' | 'false' }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: Filters): void }>()

const reference = useReference()
const clone = (f: Filters): Filters => JSON.parse(JSON.stringify(f))
const local = reactive<Filters>(clone(props.modelValue))

watch(
  () => props.modelValue,
  (v) => Object.assign(local, clone(v)),
  { deep: true },
)

const placement = computed<[string, string] | null>({
  get: () => (local.placed_from || local.placed_to ? [local.placed_from, local.placed_to] as [string, string] : null),
  set: (v: [string, string] | null) => {
    local.placed_from = v?.[0] ?? ''
    local.placed_to = v?.[1] ?? ''
  },
})

const MAIN = ['q', 'issuer_group', 'product_type', 'asset_class', 'underlying'] as const
const extraCount = computed(() => {
  const copy = { ...local } as Filters
  for (const k of MAIN) (copy as any)[k] = Array.isArray(copy[k]) ? [] : ''
  return activeFilterCount(copy)
})
const totalCount = computed(() => activeFilterCount(local))

function countOf(facet: 'product_type' | 'asset_class', code: string): number | string {
  return props.facets?.[facet].find((x) => x.value === code)?.count ?? ''
}

function emitNow() {
  emit('update:modelValue', clone(local))
}

let timer: ReturnType<typeof setTimeout> | undefined
function debouncedEmit() {
  clearTimeout(timer)
  timer = setTimeout(emitNow, 350)
}

function reset() {
  const empty = filtersFromQuery({}, { active: props.defaultActive ?? '' })
  Object.assign(local, empty)
  emitNow()
}
</script>

<style scoped>
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-bottom: 16px;
}
.search {
  width: 280px;
}
.sel {
  width: 150px;
}
.sel.wide {
  width: 200px;
}
.spacer {
  flex: 1;
}
.opt-count {
  float: right;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-left: 12px;
}
.more .row2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 12px;
}
.more .row3 {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 0 12px;
}
.range {
  display: flex;
  align-items: center;
  gap: 6px;
}
.range :deep(.el-input-number) {
  width: 90px;
}
</style>
