<template>
  <div>
    <FilterBar :model-value="filters" :facets="facets" default-active="" @update:model-value="onFilters">
      <el-button :disabled="!compare.ids.length" @click="$router.push('/market/compare')">
        <el-icon><Files /></el-icon>&nbsp;Сравнить ({{ compare.ids.length }})
      </el-button>
      <el-button :loading="exporting" @click="exportXlsx"><el-icon><Download /></el-icon>&nbsp;Excel</el-button>
    </FilterBar>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" style="margin-bottom: 12px" />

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
      <el-table-column prop="issuer_group" label="Эмитент" width="100" sortable="custom" fixed>
        <template #default="{ row }">
          <span class="dot" :style="{ background: issuerColor(row.issuer_group) }" />{{ row.issuer_group }}
        </template>
      </el-table-column>
      <el-table-column prop="series" label="Выпуск" min-width="210" sortable="custom" fixed>
        <template #default="{ row }">
          <div class="title-cell">
            <router-link :to="`/market/products/${row.id}`" class="title-link" @click.stop>{{ row.name || row.series }}</router-link>
            <div class="sub mono">{{ row.name ? row.series + ' · ' : '' }}{{ row.isin || '' }}</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="product_type" label="Вид продукта" min-width="170" sortable="custom">
        <template #default="{ row }">
          <el-tooltip :content="typeTitle(row.product_type) + (row.subtype ? ` — ${row.subtype}` : '')" placement="top" :show-after="300">
            <span>{{ typeShort(row.product_type) }}</span>
          </el-tooltip>
          <el-tag v-if="row.autocall" size="small" type="info" effect="plain" class="ml">автоколл</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Базовые активы" min-width="150">
        <template #default="{ row }">
          <el-tooltip :content="title('asset_classes', row.asset_class)" placement="top" :show-after="300">
            <span class="mono">{{ row.underlying_codes.slice(0, 4).join(', ') || '—' }}{{ row.underlying_codes.length > 4 ? ` +${row.underlying_codes.length - 4}` : '' }}</span>
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column prop="protection_level" label="Защита" width="120" sortable="custom">
        <template #default="{ row }">
          <el-tag size="small" :type="PROTECTION_TAG[row.protection_type]" effect="light">{{ protectionLabel(row.protection_type, row.protection_level) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="target_yield_pa" label="Ориентир, % год." width="104" align="right" sortable="custom">
        <template #default="{ row }"><b class="num">{{ pct(row.target_yield_pa) }}</b></template>
      </el-table-column>
      <el-table-column prop="moderate_pa" label="Умер. сценарий" width="96" align="right" sortable="custom">
        <template #default="{ row }"><span class="num">{{ pct(row.moderate_pa) }}</span></template>
      </el-table-column>
      <el-table-column prop="tenor_years" label="Срок" width="76" align="right" sortable="custom">
        <template #default="{ row }"><span class="num">{{ years(row.tenor_years) }}</span></template>
      </el-table-column>
      <el-table-column prop="placement_date" label="Размещение" width="104" sortable="custom">
        <template #default="{ row }"><span class="num">{{ formatDate(row.placement_date) }}</span></template>
      </el-table-column>
      <el-table-column prop="maturity_date" label="Погашение" width="104" sortable="custom">
        <template #default="{ row }"><span class="num">{{ formatDate(row.maturity_date) }}</span></template>
      </el-table-column>
      <el-table-column label="Статус" width="130">
        <template #default="{ row }">
          <el-tag size="small" :type="STATUS_TAG[row.status]" effect="plain">{{ title('statuses', row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="risk_rating" label="Риск" width="70" align="center" sortable="custom">
        <template #default="{ row }">{{ row.risk_rating ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="Доступ" width="76" align="center">
        <template #default="{ row }">
          <span :class="{ muted: row.investor_access !== 'retail' }">{{ ACCESS_SHORT[row.investor_access] }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="issue_price_pct" label="Цена, %" width="80" align="right" sortable="custom">
        <template #default="{ row }"><span class="num">{{ num(row.issue_price_pct) }}</span></template>
      </el-table-column>
      <el-table-column label="Маржа, % год." width="96" align="right">
        <template #default="{ row }"><span class="num">{{ pct(row.last_margin_pa) }}</span></template>
      </el-table-column>
      <el-table-column label="" width="56" align="center">
        <template #default="{ row }">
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
        :page-sizes="[25, 50, 100, 200]"
        layout="sizes, prev, pager, next"
        background
        @current-change="load"
        @size-change="load"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, type Facets, type ProductListItem } from '../api'
import { issuerColor } from '../charts'
import { compare, COMPARE_MAX, inCompare, toggleCompare } from '../compare'
import FilterBar from '../components/FilterBar.vue'
import { toApiQuery, toRouteQuery, useFilters, type Filters } from '../filters'
import { formatDate, num, pct, years } from '../format'
import { loadReference, PROTECTION_TAG, protectionLabel, STATUS_TAG, title, typeShort, typeTitle } from '../ref'

const ACCESS_SHORT: Record<string, string> = { qualified: 'квал', retail: 'все', undisclosed: '?' }

const route = useRoute()
const router = useRouter()
const { filters } = useFilters()
const facets = ref<Facets | null>(null)
const items = ref<ProductListItem[]>([])
const total = ref(0)
const loading = ref(false)
const exporting = ref(false)
const error = ref('')
const page = ref(Number(route.query.page) || 1)
const pageSize = ref(Number(localStorage.getItem('spm.catalog.pageSize')) || 50)
const sort = ref((route.query.sort as string) || 'placement_date')
const order = ref<'asc' | 'desc'>((route.query.order as 'asc' | 'desc') || 'desc')

async function load() {
  loading.value = true
  error.value = ''
  localStorage.setItem('spm.catalog.pageSize', String(pageSize.value))
  try {
    await loadReference()
    const res = await api.products({
      ...toApiQuery(filters.value),
      sort: sort.value,
      order: order.value,
      limit: pageSize.value,
      offset: (page.value - 1) * pageSize.value,
    })
    items.value = res.items
    total.value = res.total
  } catch (e: any) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function onFilters(f: Filters) {
  page.value = 1
  router.replace({ query: { ...toRouteQuery(f), sort: sort.value, order: order.value } })
}

function onSort({ prop, order: o }: { prop: string; order: 'ascending' | 'descending' | null }) {
  sort.value = o ? prop : 'placement_date'
  order.value = o === 'ascending' ? 'asc' : 'desc'
  router.replace({ query: { ...route.query, sort: sort.value, order: order.value } })
}

function openRow(row: ProductListItem) {
  router.push(`/market/products/${row.id}`)
}

function toggle(id: string) {
  if (!toggleCompare(id)) ElMessage.warning(`Сравнить можно не более ${COMPARE_MAX} выпусков`)
}

async function exportXlsx() {
  exporting.value = true
  try {
    await api.exportXlsx({ ...toApiQuery(filters.value), sort: sort.value, order: order.value })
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
watch(() => route.query, load, { deep: true })
</script>

<style scoped>
.catalog :deep(.el-table__row) {
  cursor: pointer;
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
}
.ml {
  margin-left: 6px;
}
.pager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
}
</style>
