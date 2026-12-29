<template>
  <div>
    <FilterBar :model-value="filters" :facets="facets" @update:model-value="onFilters">
      <PeriodSelect :model-value="periodCode" :periods="facets?.periods ?? []" @update:model-value="onPeriod" />
      <el-button :disabled="!compare.ids.length" @click="$router.push(PATHS.compare)">
        <el-icon><Files /></el-icon>&nbsp;Сравнить ({{ compare.ids.length }})
      </el-button>
      <el-tooltip content="Excel в формате «Монитор ОПИФ»: те же фильтры, годы, 12 мес. и выбранный период" placement="bottom">
        <el-button :loading="exporting" @click="exportXlsx"><el-icon><Download /></el-icon>&nbsp;Excel</el-button>
      </el-tooltip>
    </FilterBar>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" style="margin-bottom: 12px" />

    <div v-if="totals" class="totals">
      <span>Фондов: <b>{{ total }}</b></span>
      <span>СЧА: <b>{{ money(totals.nav_mln) }}</b></span>
      <span>Приток за период: <b :class="signClass(totals.flow_mln)">{{ money(totals.flow_mln, { signed: true }) }}</b></span>
      <span>Прибыль: <b :class="signClass(totals.profit_mln)">{{ money(totals.profit_mln, { signed: true }) }}</b></span>
      <span>
        Доходность с выплатами: средняя <b>{{ pct(totals.avg_return_total_pct) }}</b>, медиана <b>{{ pct(totals.median_return_total_pct) }}</b>
        <span class="muted">(фондов с данными: {{ totals.with_return }})</span>
      </span>
      <span>Средний TER: <b>{{ pct(totals.avg_ter_pct) }}</b></span>
    </div>

    <el-table
      v-loading="loading"
      :data="items"
      size="small"
      border
      stripe
      class="catalog"
      :default-sort="{ prop: sort, order: order === 'asc' ? 'ascending' : 'descending' }"
      @sort-change="onSort"
      @row-click="openRow"
    >
      <el-table-column width="40" align="center" fixed>
        <template #default="{ row }">
          <el-tooltip content="Добавить к сравнению" placement="right" :show-after="400">
            <el-checkbox :model-value="inCompare(row.id)" @click.stop @change="toggle(row.id)" />
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="Фонд" min-width="250" sortable="custom" fixed>
        <template #default="{ row }">
          <div class="title-cell">
            <router-link :to="PATHS.fund(row.id)" class="title-link" @click.stop>{{ row.name }}</router-link>
            <div class="sub">
              <span class="dot" :style="{ background: companyColor(row.management_company) }" />{{ row.management_company }}
              · {{ fundTypeShort(row.fund_type) }}<span v-if="row.status !== 'active'"> · {{ title('statuses', row.status) }}</span>
            </div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="asset_class" label="Класс активов" min-width="150" sortable="custom">
        <template #default="{ row }">
          <span class="dot" :style="{ background: classColor(row.asset_class) }" />{{ title('asset_classes', row.asset_class) }}
          <div v-if="row.specialization" class="sub">{{ row.specialization }}</div>
        </template>
      </el-table-column>
      <el-table-column prop="nav_mln" label="СЧА, млн руб." width="112" align="right" sortable="custom">
        <template #default="{ row }">
          <span class="num">{{ mln(row.nav_mln) }}</span>
          <div v-if="row.nav_rank" class="sub">место {{ row.nav_rank }}</div>
        </template>
      </el-table-column>
      <el-table-column :label="periodHeader" align="center">
        <el-table-column prop="return_unit_pct" label="Пай, %" width="84" align="right" sortable="custom">
          <template #default="{ row }"><span class="num" :class="signClass(row.period?.return_unit_pct)">{{ pct(row.period?.return_unit_pct) }}</span></template>
        </el-table-column>
        <el-table-column prop="payouts_pct" label="Выплаты, %" width="92" align="right" sortable="custom">
          <template #default="{ row }"><span class="num">{{ paysOut(row.payout_policy) ? pct(row.period?.payouts_pct) : '' }}</span></template>
        </el-table-column>
        <el-table-column prop="return_total_pct" label="С выплатами, %" width="112" align="right" sortable="custom">
          <template #default="{ row }">
            <b class="num" :class="signClass(row.period?.return_total_pct)">{{ pct(row.period?.return_total_pct) }}</b>
            <div v-if="row.period?.from_first_price" class="sub" title="С первой оценки пая. Не входит в среднюю доходность за период.">
              с {{ formatDate(row.period.start) }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="flow_mln" label="Приток, млн" width="100" align="right" sortable="custom">
          <template #default="{ row }"><span class="num" :class="signClass(row.period?.flow_mln)">{{ smln(row.period?.flow_mln) }}</span></template>
        </el-table-column>
        <el-table-column prop="profit_mln" label="Прибыль, млн" width="104" align="right" sortable="custom">
          <template #default="{ row }"><span class="num" :class="signClass(row.period?.profit_mln)">{{ smln(row.period?.profit_mln) }}</span></template>
        </el-table-column>
      </el-table-column>
      <el-table-column prop="ter_pct" label="TER, %" width="80" align="right" sortable="custom">
        <template #default="{ row }"><span class="num">{{ pct(row.ter_pct) }}</span></template>
      </el-table-column>
      <el-table-column prop="management_fee_pct" label="Вознагр. УК, %" width="104" align="right" sortable="custom">
        <template #default="{ row }"><span class="num">{{ pct(row.management_fee_pct) }}</span></template>
      </el-table-column>
      <el-table-column label="Выплаты дохода" width="128">
        <template #default="{ row }">
          <span :class="{ muted: !paysOut(row.payout_policy) }">{{ title('payout_policies', row.payout_policy) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="Стиль" width="96">
        <template #default="{ row }">{{ STYLE_SHORT[row.management_style ?? ''] ?? '–' }}</template>
      </el-table-column>
      <el-table-column label="" width="60" align="center">
        <template #default="{ row }">
          <el-tooltip v-if="row.uk_link_status === 'unconfirmed'" content="Ссылка на сайт УК не подтверждена полностью" placement="left">
            <el-icon class="warn"><WarningFilled /></el-icon>
          </el-tooltip>
          <el-tooltip v-if="row.document_count" :content="`Документов: ${row.document_count}`" placement="left">
            <el-icon><Document /></el-icon>
          </el-tooltip>
        </template>
      </el-table-column>
    </el-table>

    <div class="pager">
      <span class="muted">Найдено: {{ total }}</span>
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="PAGE_SIZES"
        layout="sizes, prev, pager, next"
        background
        @current-change="onPager"
        @size-change="onPager"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, type Facets, type FundListItem, type Totals } from '../api'
import { classColor, companyColor } from '../charts'
import { compare, COMPARE_MAX, inCompare, toggleCompare } from '../compare'
import FilterBar from '../components/FilterBar.vue'
import PeriodSelect from '../components/PeriodSelect.vue'
import { toApiQuery, toRouteQuery, useFilters, type Filters } from '../filters'
import { formatDate, mln, money, pct, signClass, smln } from '../format'
import { PATHS } from '../paths'
import { fundTypeShort, loadReference, paysOut, title } from '../ref'

const STYLE_SHORT: Record<string, string> = { active: 'активный', passive: 'пассивный', undisclosed: '–' }

const route = useRoute()
const router = useRouter()
const { filters, period } = useFilters()
const facets = ref<Facets | null>(null)
const items = ref<FundListItem[]>([])
const total = ref(0)
const totals = ref<Totals | null>(null)
const resolvedPeriod = ref<string | null>(null)
const loading = ref(false)
const exporting = ref(false)
const error = ref('')
const PAGE_SIZES = [25, 50, 100, 200]
const page = ref(1)
const pageSize = ref(50)
const sort = ref('nav_mln')
const order = ref<'asc' | 'desc'>('desc')

// page, page size and sort live in the address, so «Назад» from a fund card returns to the same page
function syncFromQuery() {
  const q = route.query
  page.value = Math.max(1, Number(q.page) || 1)
  const size = Number(q.size) || Number(localStorage.getItem('pifm.catalog.pageSize'))
  pageSize.value = PAGE_SIZES.includes(size) ? size : 50
  sort.value = (q.sort as string) || 'nav_mln'
  order.value = q.order === 'asc' ? 'asc' : 'desc'
}
syncFromQuery()

/** The current address without the page number: a new filter, period or sort starts from page 1. */
function queryFromStart(extra: Record<string, string>) {
  const q: Record<string, any> = { ...route.query, ...extra }
  delete q.page
  return q
}

const periodCode = computed(() => period.value ?? resolvedPeriod.value ?? facets.value?.default_period ?? null)
const periodInfo = computed(() => facets.value?.periods.find((p) => p.code === periodCode.value) ?? null)
const periodHeader = computed(() => {
  const p = periodInfo.value
  if (!p) return 'За период'
  return p.start && p.end ? `${p.title}: ${formatDate(p.start)} – ${formatDate(p.end)}` : p.title
})

async function load() {
  loading.value = true
  error.value = ''
  localStorage.setItem('pifm.catalog.pageSize', String(pageSize.value))
  try {
    await loadReference()
    const res = await api.funds({
      ...toApiQuery(filters.value),
      period: period.value,
      sort: sort.value,
      order: order.value,
      limit: pageSize.value,
      offset: (page.value - 1) * pageSize.value,
    })
    items.value = res.items
    total.value = res.total
    totals.value = res.totals
    resolvedPeriod.value = res.period
  } catch (e: any) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function baseQuery(): Record<string, string> {
  const q: Record<string, string> = { sort: sort.value, order: order.value, size: String(pageSize.value) }
  if (period.value) q.period = period.value
  return q
}

function onFilters(f: Filters) {
  router.replace({ query: { ...toRouteQuery(f), ...baseQuery() } })
}

function onPeriod(code: string) {
  router.replace({ query: queryFromStart({ period: code }) })
}

function onSort({ prop, order: o }: { prop: string; order: 'ascending' | 'descending' | null }) {
  router.replace({ query: queryFromStart({ sort: o ? prop : 'nav_mln', order: o === 'ascending' ? 'asc' : 'desc' }) })
}

function onPager() {
  const q: Record<string, any> = { ...route.query, size: String(pageSize.value) }
  if (page.value > 1) q.page = String(page.value)
  else delete q.page
  router.replace({ query: q })
}

function openRow(row: FundListItem) {
  router.push(PATHS.fund(row.id))
}

function toggle(id: string) {
  if (!toggleCompare(id)) ElMessage.warning(`Сравнить можно не более ${COMPARE_MAX} фондов`)
}

async function exportXlsx() {
  exporting.value = true
  try {
    // no period list: the file gets every period of the cards, so it can be edited and uploaded back
    await api.exportXlsx({
      ...toApiQuery(filters.value),
      sort: ['nav_mln', 'name', 'management_company', 'ter_pct', 'management_fee_pct', 'asset_class'].includes(sort.value) ? sort.value : 'nav_mln',
      order: order.value,
    })
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  load()
  facets.value = await api.facets().catch(() => null)
})
watch(
  () => route.query,
  () => {
    syncFromQuery()
    load()
  },
  { deep: true },
)
</script>

<style scoped>
.catalog :deep(.el-table__row) {
  cursor: pointer;
}
.totals {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 20px;
  font-size: 13px;
  color: #444;
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 8px 14px;
  margin-bottom: 12px;
}
.dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}
.title-cell {
  line-height: 1.3;
}
.title-link {
  color: var(--el-color-primary);
  text-decoration: none;
  font-weight: 500;
}
.title-link:hover {
  text-decoration: underline;
}
.sub {
  color: #888;
  font-size: 11px;
  line-height: 1.3;
}
.num {
  font-variant-numeric: tabular-nums;
}
.neg {
  color: #c62828;
}
.warn {
  color: #d28e05;
  margin-right: 4px;
}
.pager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
}
</style>
