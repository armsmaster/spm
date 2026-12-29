<template>
  <div v-loading="loading">
    <FilterBar :model-value="filters" :facets="facets" @update:model-value="apply">
      <PeriodSelect :model-value="periodCode" :periods="data?.periods ?? facets?.periods ?? []" @update:model-value="setPeriod" />
      <OrganizationColors domain="funds" />
    </FilterBar>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" class="block" />

    <template v-if="data">
      <div class="legend">
        <span class="muted">Структура СЧА по классам активов:</span>
        <span v-for="c in classes" :key="c.code" class="lg"><span class="sw" :style="{ background: classColor(c.code) }" />{{ c.title }}</span>
        <span class="muted right">Показатели за «{{ data.period?.title || periodCode }}»; всего СЧА {{ money(data.total_nav_mln) }}</span>
      </div>

      <el-table
        :data="data.items"
        size="small"
        border
        row-key="company"
        :default-sort="{ prop: 'nav_mln', order: 'descending' }"
        class="companies"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand">
              <el-table :data="row.funds_list" size="small" class="clickable" @row-click="(r: FundPoint) => $router.push(PATHS.fund(r.id))">
                <el-table-column label="Фонд" min-width="260">
                  <template #default="{ row: fp }">
                    <span class="dot" :style="{ background: classColor(fp.asset_class) }" />{{ fp.name }}
                    <span class="muted"> · {{ title('asset_classes', fp.asset_class) }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="СЧА, млн" width="110" align="right"><template #default="{ row: fp }">{{ mln(fp.nav_mln) }}</template></el-table-column>
                <el-table-column label="С выплатами, %" width="120" align="right">
                  <template #default="{ row: fp }"><b :class="signClass(fp.return_total_pct)">{{ pct(fp.return_total_pct) }}</b></template>
                </el-table-column>
                <el-table-column label="Приток, млн" width="110" align="right">
                  <template #default="{ row: fp }"><span :class="signClass(fp.flow_mln)">{{ smln(fp.flow_mln) }}</span></template>
                </el-table-column>
                <el-table-column label="Прибыль, млн" width="110" align="right">
                  <template #default="{ row: fp }"><span :class="signClass(fp.profit_mln)">{{ smln(fp.profit_mln) }}</span></template>
                </el-table-column>
                <el-table-column label="TER, %" width="80" align="right"><template #default="{ row: fp }">{{ pct(fp.ter_pct) }}</template></el-table-column>
                <el-table-column label="Выплаты" width="130"><template #default="{ row: fp }">{{ title('payout_policies', fp.payout_policy) }}</template></el-table-column>
              </el-table>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="company" label="Управляющая компания" min-width="200" sortable fixed>
          <template #default="{ row }">
            <span class="dot" :style="{ background: companyColor(row.company) }" />
            <router-link :to="catalogLink(row.company)" class="title-link">{{ row.company }}</router-link>
          </template>
        </el-table-column>
        <el-table-column prop="funds" label="Фондов" width="80" align="right" sortable />
        <el-table-column prop="nav_mln" label="СЧА, млн руб." width="120" align="right" sortable>
          <template #default="{ row }"><span class="num">{{ mln(row.nav_mln) }}</span></template>
        </el-table-column>
        <el-table-column prop="nav_share_pct" label="Доля, %" width="84" align="right" sortable>
          <template #default="{ row }"><span class="num">{{ fixed(row.nav_share_pct, 1) }}</span></template>
        </el-table-column>
        <el-table-column label="Классы активов" min-width="170">
          <template #default="{ row }">
            <el-tooltip placement="top" :show-after="200">
              <template #content>
                <div v-for="c in row.classes" :key="c.code">{{ c.title }}: {{ c.funds }} ф., {{ money(c.nav_mln) }}</div>
              </template>
              <div class="segbar">
                <span
                  v-for="c in row.classes"
                  :key="c.code"
                  class="seg"
                  :style="{ width: `${share(c.nav_mln, row.nav_mln)}%`, background: classColor(c.code) }"
                />
              </div>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="flow_mln" label="Приток, млн" width="110" align="right" sortable>
          <template #default="{ row }"><span class="num" :class="signClass(row.flow_mln)">{{ smln(row.flow_mln) }}</span></template>
        </el-table-column>
        <el-table-column prop="profit_mln" label="Прибыль, млн" width="112" align="right" sortable>
          <template #default="{ row }"><span class="num" :class="signClass(row.profit_mln)">{{ smln(row.profit_mln) }}</span></template>
        </el-table-column>
        <el-table-column prop="avg_return_total_pct" label="Доходность средняя, %" width="120" align="right" sortable>
          <template #default="{ row }"><span class="num" :class="signClass(row.avg_return_total_pct)">{{ pct(row.avg_return_total_pct) }}</span></template>
        </el-table-column>
        <el-table-column prop="median_return_total_pct" label="Медиана, %" width="96" align="right" sortable>
          <template #default="{ row }"><span class="num">{{ pct(row.median_return_total_pct) }}</span></template>
        </el-table-column>
        <el-table-column prop="avg_ter_pct" label="TER средний, %" width="104" align="right" sortable>
          <template #default="{ row }"><span class="num">{{ pct(row.avg_ter_pct) }}</span></template>
        </el-table-column>
        <el-table-column prop="payout_funds" label="С выплатами" width="100" align="right" sortable />
      </el-table>
      <p class="note">
        Средняя доходность – простая по фондам УК с данными за период, не взвешена по СЧА. Строку можно раскрыть: фонды УК со ссылками на карточки.
      </p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { api, type Companies, type Facets, type FundPoint } from '../api'
import { classColor, companyColor } from '../charts'
import OrganizationColors from '@spm/platform/src/components/OrganizationColors.vue'
import FilterBar from '../components/FilterBar.vue'
import PeriodSelect from '../components/PeriodSelect.vue'
import { toApiQuery, toRouteQuery, useFilters } from '../filters'
import { fixed, mln, money, num, pct, signClass, smln } from '../format'
import { PATHS } from '../paths'
import { loadReference, title } from '../ref'

const { filters, period, apply, setPeriod } = useFilters()

/** The catalog with the same filters and period, narrowed to one management company. */
function catalogLink(company: string) {
  const query: Record<string, string | string[]> = { ...toRouteQuery(filters.value), management_company: company }
  if (periodCode.value) query.period = periodCode.value
  return { path: PATHS.catalog, query }
}
const data = ref<Companies | null>(null)
const facets = ref<Facets | null>(null)
const loading = ref(false)
const error = ref('')

const periodCode = computed(() => period.value ?? data.value?.period?.code ?? null)
const classes = computed(() => {
  const seen = new Map<string, string>()
  for (const c of data.value?.items ?? []) for (const x of c.classes) seen.set(x.code, x.title)
  return [...seen.entries()].map(([code, t]) => ({ code, title: t }))
})

function share(part: number | null, whole: number | null): number {
  return part && whole ? Math.max(0.5, (part / whole) * 100) : 0
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadReference()
    data.value = await api.companies({ ...toApiQuery(filters.value), period: period.value })
  } catch (e: any) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  load()
  facets.value = await api.facets().catch(() => null)
})
watch([filters, period], load, { deep: true })
</script>

<style scoped>
.block {
  margin-bottom: 12px;
}
.legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
  font-size: 13px;
  margin-bottom: 10px;
}
.legend .right {
  margin-left: auto;
}
.lg {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.sw {
  width: 12px;
  height: 12px;
  border-radius: 3px;
}
.segbar {
  display: flex;
  gap: 2px;
  height: 10px;
  width: 100%;
}
.seg {
  display: block;
  height: 100%;
  border-radius: 2px;
}
.title-link {
  color: var(--el-color-primary);
  text-decoration: none;
  font-weight: 500;
}
.title-link:hover {
  text-decoration: underline;
}
.expand {
  padding: 4px 12px 8px 48px;
}
.clickable :deep(tr) {
  cursor: pointer;
}
.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}
.num {
  font-variant-numeric: tabular-nums;
}
.neg {
  color: #c62828;
}
.note {
  font-size: 12px;
  color: #777;
}
</style>
