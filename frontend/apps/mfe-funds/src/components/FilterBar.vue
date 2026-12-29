<template>
  <div class="filter-bar">
    <el-input
      v-model="local.q"
      class="search"
      clearable
      placeholder="Поиск: фонд, УК, стратегия, ISIN…"
      :prefix-icon="Search"
      @input="debouncedEmit"
      @clear="emitNow"
    />
    <el-select
      v-model="local.management_company"
      multiple
      filterable
      collapse-tags
      clearable
      placeholder="Управляющая компания"
      class="sel wide"
      @change="emitNow"
    >
      <el-option v-for="o in facets?.management_company ?? []" :key="String(o.value)" :label="String(o.value)" :value="o.value">
        <span class="dot" :style="{ background: companyColor(String(o.value)) }" />
        <span>{{ o.value }}</span>
        <span class="opt-count">{{ o.count }}</span>
      </el-option>
    </el-select>
    <el-select v-model="local.asset_class" multiple collapse-tags clearable placeholder="Класс активов" class="sel wide" @change="emitNow">
      <el-option v-for="a in classOptions" :key="a.code" :label="a.title" :value="a.code">
        <span class="dot" :style="{ background: classColor(a.code) }" />
        <span>{{ a.title }}</span>
        <span class="opt-count">{{ a.count }}</span>
      </el-option>
    </el-select>
    <el-select v-model="local.has_payouts" clearable placeholder="Выплаты дохода" class="sel" @change="emitNow">
      <el-option label="С выплатой дохода" value="true" />
      <el-option label="Без выплат" value="false" />
    </el-select>
    <el-popover placement="bottom-end" :width="480" trigger="click">
      <template #reference>
        <el-button :type="extraCount ? 'primary' : 'default'" plain>
          <el-icon><Filter /></el-icon>&nbsp;Ещё фильтры<span v-if="extraCount">&nbsp;({{ extraCount }})</span>
        </el-button>
      </template>
      <el-form label-position="top" size="small" class="more">
        <div class="row2">
          <el-form-item label="Тип фонда">
            <el-select v-model="local.fund_type" multiple collapse-tags clearable placeholder="любой" @change="emitNow">
              <el-option v-for="t in reference.ref?.fund_types ?? []" :key="t.code" :label="t.title" :value="t.code">
                <span>{{ t.title }}</span><span class="opt-count">{{ countOf('fund_type', t.code) }}</span>
              </el-option>
            </el-select>
          </el-form-item>
          <el-form-item label="Стиль управления">
            <el-select v-model="local.management_style" multiple collapse-tags clearable placeholder="любой" @change="emitNow">
              <el-option v-for="t in reference.ref?.management_styles ?? []" :key="t.code" :label="t.title" :value="t.code">
                <span>{{ t.title }}</span><span class="opt-count">{{ countOf('management_style', t.code) }}</span>
              </el-option>
            </el-select>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="Периодичность выплат">
            <el-select v-model="local.payout_policy" multiple collapse-tags clearable placeholder="любая" @change="emitNow">
              <el-option v-for="t in reference.ref?.payout_policies ?? []" :key="t.code" :label="t.title" :value="t.code">
                <span>{{ t.title }}</span><span class="opt-count">{{ countOf('payout_policy', t.code) }}</span>
              </el-option>
            </el-select>
          </el-form-item>
          <el-form-item label="Для кого">
            <el-select v-model="local.investor_access" multiple collapse-tags clearable placeholder="любые" @change="emitNow">
              <el-option v-for="t in reference.ref?.investor_access ?? []" :key="t.code" :label="t.title" :value="t.code" />
            </el-select>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="СЧА, млрд руб.">
            <div class="range">
              <el-input-number v-model="navMinBln" :min="0" :controls="false" placeholder="от" @change="emitNow" />
              <span>–</span>
              <el-input-number v-model="navMaxBln" :min="0" :controls="false" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
          <el-form-item label="TER, % в год">
            <div class="range">
              <el-input-number v-model="local.ter_min" :min="0" :step="0.1" :controls="false" placeholder="от" @change="emitNow" />
              <span>–</span>
              <el-input-number v-model="local.ter_max" :min="0" :step="0.1" :controls="false" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="Вознаграждение УК, % в год">
            <div class="range">
              <el-input-number v-model="local.fee_min" :min="0" :step="0.1" :controls="false" placeholder="от" @change="emitNow" />
              <span>–</span>
              <el-input-number v-model="local.fee_max" :min="0" :step="0.1" :controls="false" placeholder="до" @change="emitNow" />
            </div>
          </el-form-item>
          <el-form-item label="Статус фонда">
            <el-select v-model="local.status" multiple collapse-tags clearable placeholder="любой" @change="emitNow">
              <el-option v-for="s in reference.ref?.statuses ?? []" :key="s.code" :label="s.title" :value="s.code" />
            </el-select>
          </el-form-item>
        </div>
        <div class="row2">
          <el-form-item label="Ссылка на сайт УК">
            <el-select v-model="local.uk_link_status" multiple collapse-tags clearable placeholder="не важно" @change="emitNow">
              <el-option v-for="s in reference.ref?.uk_link_statuses ?? []" :key="s.code" :label="s.title" :value="s.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="Прикреплённые документы">
            <el-select v-model="local.has_documents" clearable placeholder="не важно" @change="emitNow">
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
import { classColor, companyColor } from '../charts'
import { activeFilterCount, filtersFromQuery, type Filters } from '../filters'
import { useReference } from '../ref'

const props = defineProps<{ modelValue: Filters; facets: Facets | null }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: Filters): void }>()

const reference = useReference()
const clone = (f: Filters): Filters => JSON.parse(JSON.stringify(f))
const local = reactive<Filters>(clone(props.modelValue))

watch(
  () => props.modelValue,
  (v) => Object.assign(local, clone(v)),
  { deep: true },
)

// NAV is filtered in RUB mln on the server; people think of fund size in billions.
const toBln = (v: number | null) => (v === null ? undefined : v / 1000)
const navMinBln = computed<number | undefined>({
  get: () => toBln(local.nav_min),
  set: (v) => (local.nav_min = v === undefined || v === null ? null : Math.round(v * 1000 * 100) / 100),
})
const navMaxBln = computed<number | undefined>({
  get: () => toBln(local.nav_max),
  set: (v) => (local.nav_max = v === undefined || v === null ? null : Math.round(v * 1000 * 100) / 100),
})

const classOptions = computed(() =>
  (reference.ref?.asset_classes ?? [])
    .map((a) => ({ code: a.code, title: a.title, count: countOf('asset_class', a.code) }))
    .filter((a) => a.count !== '' || local.asset_class.includes(a.code)),
)

const MAIN = ['q', 'management_company', 'asset_class', 'has_payouts'] as const
const extraCount = computed(() => {
  const copy = clone(local)
  for (const k of MAIN) (copy as any)[k] = Array.isArray(copy[k]) ? [] : ''
  return activeFilterCount(copy)
})
const totalCount = computed(() => activeFilterCount(local))

function countOf(facet: 'fund_type' | 'asset_class' | 'management_style' | 'payout_policy', code: string): number | string {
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
  Object.assign(local, filtersFromQuery({}))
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
  width: 170px;
}
.sel.wide {
  width: 220px;
}
.spacer {
  flex: 1;
}
.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 8px;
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
.range {
  display: flex;
  align-items: center;
  gap: 6px;
}
.range :deep(.el-input-number) {
  width: 92px;
}
</style>
