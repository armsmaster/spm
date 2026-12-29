<template>
  <div v-loading="loading" class="dashboard">
    <FilterBar :model-value="filters" :facets="facets" default-active="true" @update:model-value="apply">
      <span v-if="data" class="muted">данные на {{ formatDate(data.as_of) }}</span>
      <el-button @click="openCatalog"><el-icon><Grid /></el-icon>&nbsp;Открыть списком</el-button>
      <OrganizationColors domain="catalog" />
    </FilterBar>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" class="block" />

    <template v-if="data">
      <div class="kpis">
        <StatTile label="Выпусков в выборке" :value="data.kpi.total" :hint="`эмитентов: ${data.kpi.issuers}`" :to="catalogLink()" />
        <StatTile label="Действующих предложений" :value="data.kpi.active" :hint="`плановых: ${data.kpi.planned}`" />
        <StatTile label="Новых за 30 дней" :value="data.kpi.new_30d" hint="по дате начала размещения" />
        <StatTile label="Медианный ориентир дохода" :value="pct(data.kpi.median_yield_active, 1)" hint="действующие, % годовых" />
        <StatTile label="Медианный срок" :value="years(data.kpi.median_tenor_active)" hint="действующие" />
        <StatTile label="С полной защитой капитала" :value="pct(data.kpi.full_protection_share, 0)" hint="доля действующих" />
        <StatTile label="Только для квалов" :value="pct(data.kpi.qualified_share, 0)" hint="доля действующих" />
        <StatTile
          label="Медианная маржа эмитента"
          :value="data.kpi.valued ? pct(data.kpi.median_margin_pa, 2) + ' год.' : '—'"
          :hint="data.kpi.valued ? `по нашим оценкам: ${data.kpi.valued}` : 'оценок пока нет'"
        />
      </div>

      <div class="grid g2">
        <ChartCard
          title="Что выпускают: виды продуктов"
          subtitle="Количество выпусков по видам, в разрезе эмитентов. Клик — отфильтровать по виду"
          :empty="!data.by_type.length"
          :table="typeTable"
        >
          <EChart :option="typeOption" :height="`${Math.max(260, data.by_type.length * 34 + 60)}px`" @item-click="onTypeClick" />
        </ChartCard>
        <ChartCard
          title="Кто что предлагает"
          subtitle="Эмитент × вид продукта, число выпусков. Клик по ячейке — список выпусков"
          :empty="!data.issuer_type.issuers.length"
          :table="matrixTable"
        >
          <EChart :option="matrixOption" :height="`${Math.max(260, data.by_type.length * 34 + 60)}px`" @item-click="onMatrixClick" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Динамика размещений"
          :subtitle="`Выпуски по месяцам начала размещения${data.trend.undated ? `; без даты — ${data.trend.undated}` : ''}`"
          :empty="!data.trend.by_issuer.some((s) => s.counts.some(Boolean))"
          :table="trendTable"
        >
          <template #actions>
            <el-radio-group v-model="trendBy" size="small">
              <el-radio-button value="issuer">Эмитенты</el-radio-button>
              <el-radio-button value="type">Виды</el-radio-button>
            </el-radio-group>
          </template>
          <EChart :option="trendOption" height="300px" />
        </ChartCard>
        <ChartCard
          title="Уровень доходности во времени"
          subtitle="Медиана заявленного ориентира дохода по месяцам размещения, % годовых"
          :empty="!data.trend.median_yield.some((v) => v !== null)"
          :table="yieldTrendTable"
        >
          <EChart :option="yieldTrendOption" height="300px" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Ориентир дохода по видам продуктов"
          subtitle="Разброс заявленной доходности, % годовых: медиана, межквартильный размах, мин–макс"
          :empty="!data.yield_by_type.length"
          :table="boxTable"
        >
          <EChart :option="boxOption" :height="`${Math.max(240, data.yield_by_type.length * 36 + 60)}px`" />
        </ChartCard>
        <ChartCard
          title="Доходность и срок"
          subtitle="Каждая точка — выпуск; цвет и форма — эмитент. Клик — карточка выпуска"
          :empty="!data.yield_scatter.length"
          :table="scatterTable"
        >
          <EChart :option="scatterOption" height="340px" @item-click="onScatterClick" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard title="Классы базовых активов" subtitle="Число выпусков" :empty="!data.asset_classes.length" :table="assetTable">
          <EChart :option="assetOption" :height="`${Math.max(220, data.asset_classes.length * 30 + 40)}px`" @item-click="onAssetClick" />
        </ChartCard>
        <ChartCard
          title="Популярные базовые активы"
          subtitle="На что чаще всего строят продукты; клик — выпуски на этот актив"
          :empty="!data.top_underlyings.length"
          :table="underlyingTable"
        >
          <EChart :option="underlyingOption" :height="`${Math.max(220, topUnderlyings.length * 26 + 40)}px`" @item-click="onUnderlyingClick" />
        </ChartCard>
      </div>

      <div class="grid g4">
        <ChartCard title="Защита капитала" :empty="!data.protection.length" :table="simpleTable(data.protection.map((x) => [x.title, x.count]))">
          <EChart :option="smallBar(data.protection.map((x) => x.title), data.protection.map((x) => x.count))" height="200px" />
        </ChartCard>
        <ChartCard title="Срок до погашения" :table="simpleTable(data.tenor.map((x) => [x.bucket, x.count]))">
          <EChart :option="smallBar(data.tenor.map((x) => x.bucket), data.tenor.map((x) => x.count))" height="200px" />
        </ChartCard>
        <ChartCard title="Риск-рейтинг паспорта (из 7)" :table="simpleTable(data.risk.map((x) => [x.value ?? 'нет', x.count]))">
          <EChart :option="smallBar(data.risk.map((x) => (x.value === null ? 'нет' : String(x.value))), data.risk.map((x) => x.count), false)" height="200px" />
        </ChartCard>
        <ChartCard title="Заявленный доход, % годовых" :table="simpleTable(data.yield_distribution.map((x) => [x.bucket, x.count]))">
          <EChart :option="smallBar(data.yield_distribution.map((x) => x.bucket), data.yield_distribution.map((x) => x.count), false)" height="200px" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard title="Последние выпуски" subtitle="По дате начала размещения">
          <el-table :data="data.latest" size="small" class="clickable-rows" @row-click="(r: any) => $router.push(`/market/products/${r.id}`)">
            <el-table-column label="Дата" width="96">
              <template #default="{ row }"><span class="num">{{ formatDate(row.placement_date) }}</span></template>
            </el-table-column>
            <el-table-column label="Выпуск" min-width="180">
              <template #default="{ row }">
                <span class="issuer-dot" :style="{ background: issuerColor(row.issuer_group) }" />
                <b>{{ row.issuer_group }}</b> {{ row.name || row.series }}
              </template>
            </el-table-column>
            <el-table-column label="Вид" min-width="120">
              <template #default="{ row }">{{ typeShort(row.product_type) }}</template>
            </el-table-column>
            <el-table-column label="Активы" min-width="110">
              <template #default="{ row }"><span class="mono">{{ row.underlying_codes.slice(0, 4).join(', ') }}</span></template>
            </el-table-column>
            <el-table-column label="Доход" width="80" align="right">
              <template #default="{ row }"><span class="num">{{ pct(row.yield, 1) }}</span></template>
            </el-table-column>
          </el-table>
        </ChartCard>
        <ChartCard
          title="Маржа эмитентов по нашим оценкам"
          subtitle="Медиана (цена размещения − теоретическая стоимость) в % годовых"
          :empty="!data.kpi.valued"
          :table="simpleTable(data.margins_by_issuer.filter((m) => m.valued).map((m) => [m.issuer, m.median_margin_pa, m.valued]), ['Эмитент', 'Маржа, % год.', 'Оценок'])"
        >
          <EChart :option="marginOption" height="260px" />
        </ChartCard>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api, type Dashboard, type Facets } from '../api'
import { barEnd, categoryAxis, INK_2, issuerColor, issuerSymbol, legendBase, SEQUENTIAL, SERIES, textStyle, tooltipBase, valueAxis } from '../charts'
import ChartCard from '@spm/platform/src/components/ChartCard.vue'
import OrganizationColors from '@spm/platform/src/components/OrganizationColors.vue'
import EChart from '@spm/platform/src/components/EChart.vue'
import FilterBar from '../components/FilterBar.vue'
import StatTile from '@spm/platform/src/components/StatTile.vue'
import { toApiQuery, toRouteQuery, useFilters, type Filters } from '../filters'
import { formatDate, monthLabel, pct, years } from '../format'
import { loadReference, typeShort, typeTitle } from '../ref'

const router = useRouter()
const DEFAULTS: Partial<Filters> = { active: 'true' }
const { filters, apply } = useFilters(DEFAULTS)

const data = ref<Dashboard | null>(null)
const facets = ref<Facets | null>(null)
const loading = ref(false)
const error = ref('')
const trendBy = ref<'issuer' | 'type'>('issuer')

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadReference()
    data.value = await api.dashboard(toApiQuery(filters.value))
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
watch(filters, load, { deep: true })

function catalogLink(extra: Partial<Filters> = {}) {
  return { path: '/market/products', query: toRouteQuery({ ...filters.value, ...extra }) }
}
function openCatalog() {
  router.push(catalogLink())
}

const issuers = computed(() => data.value?.issuer_type.issuers ?? [])

function simpleTable(rows: Array<Array<string | number | null>>, columns = ['', 'Выпусков']) {
  return { columns, rows }
}

// ---------------- product types (stacked by issuer)
const typesSorted = computed(() => [...(data.value?.by_type ?? [])].sort((a, b) => a.count - b.count))
const typeOption = computed(() => ({
  textStyle,
  tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' } },
  legend: { ...legendBase, data: issuers.value },
  grid: { left: 8, right: 24, top: 32, bottom: 8, containLabel: true },
  xAxis: valueAxis({ minInterval: 1 }),
  yAxis: categoryAxis(typesSorted.value.map((t) => t.short), { axisLabel: { color: INK_2, fontSize: 11, width: 170, overflow: 'truncate' } }),
  series: issuers.value.map((g) => ({
    name: g,
    type: 'bar',
    stack: 'types',
    barMaxWidth: 22,
    itemStyle: { color: issuerColor(g), borderColor: '#fff', borderWidth: 1 },
    emphasis: { focus: 'series' },
    data: typesSorted.value.map((t) => ({ value: t.issuers[g] || 0, code: t.code })),
  })),
}))
const typeTable = computed(() => ({
  columns: ['Вид продукта', 'Выпусков', 'Действующих', 'Медиана дохода, %', ...issuers.value],
  rows: [...typesSorted.value].reverse().map((t) => [t.title, t.count, t.active, t.median_yield, ...issuers.value.map((g) => t.issuers[g] || 0)]),
}))
function onTypeClick(p: any) {
  const code = p.data?.code
  if (code) apply({ ...filters.value, product_type: [code] })
}

// ---------------- issuer × type heatmap
const matrixOption = computed(() => {
  const it = data.value!.issuer_type
  const cells: Array<[number, number, number]> = []
  it.matrix.forEach((row, gi) => row.forEach((v, ti) => cells.push([gi, ti, v])))
  const max = Math.max(1, ...cells.map((c) => c[2]))
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => `<b>${it.issuers[p.value[0]]}</b><br/>${typeTitle(it.types[p.value[1]].code)}<br/>Выпусков: <b>${p.value[2]}</b>`,
    },
    grid: { left: 8, right: 16, top: 8, bottom: 8, containLabel: true },
    xAxis: categoryAxis(it.issuers, { position: 'top', splitArea: { show: false } }),
    yAxis: categoryAxis(it.types.map((t) => t.short), { inverse: true, axisLabel: { color: INK_2, fontSize: 11, width: 170, overflow: 'truncate' } }),
    visualMap: { show: false, min: 0, max, inRange: { color: ['#f3f7fc', ...SEQUENTIAL] } },
    series: [
      {
        type: 'heatmap',
        data: cells,
        label: { show: true, formatter: (p: any) => (p.value[2] ? p.value[2] : ''), color: '#191919', fontSize: 12 },
        itemStyle: { borderColor: '#fff', borderWidth: 2, borderRadius: 4 },
        emphasis: { itemStyle: { borderColor: '#191919', borderWidth: 1 } },
      },
    ],
  }
})
const matrixTable = computed(() => {
  const it = data.value!.issuer_type
  return { columns: ['Вид продукта', ...it.issuers], rows: it.types.map((t, ti) => [t.short, ...it.matrix.map((row) => row[ti])]) }
})
function onMatrixClick(p: any) {
  const it = data.value!.issuer_type
  if (!p.value?.[2]) return
  router.push(catalogLink({ issuer_group: [it.issuers[p.value[0]]], product_type: [it.types[p.value[1]].code] }))
}

// ---------------- trend
const trendOption = computed(() => {
  const t = data.value!.trend
  const byIssuer = trendBy.value === 'issuer'
  const TOP = 7
  let series: Array<{ name: string; color: string; counts: number[] }>
  if (byIssuer) {
    series = t.by_issuer.map((s) => ({ name: s.issuer, color: issuerColor(s.issuer), counts: s.counts }))
  } else {
    const ranked = [...t.by_type].sort((a, b) => b.counts.reduce((x, y) => x + y, 0) - a.counts.reduce((x, y) => x + y, 0))
    series = ranked.slice(0, TOP).map((s, i) => ({ name: s.short, color: SERIES[i], counts: s.counts }))
    if (ranked.length > TOP) {
      const other = t.months.map((_, mi) => ranked.slice(TOP).reduce((acc, s) => acc + s.counts[mi], 0))
      series.push({ name: 'Другие виды', color: '#9e9e9e', counts: other })
    }
  }
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { ...legendBase, type: 'scroll', data: series.map((s) => s.name) },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    xAxis: categoryAxis(t.months.map(monthLabel)),
    yAxis: valueAxis({ minInterval: 1 }),
    series: series.map((s) => ({
      name: s.name,
      type: 'bar',
      stack: 'm',
      barMaxWidth: 28,
      itemStyle: { color: s.color, borderColor: '#fff', borderWidth: 1 },
      emphasis: { focus: 'series' },
      data: s.counts,
    })),
  }
})
const trendTable = computed(() => {
  const t = data.value!.trend
  return {
    columns: ['Месяц', ...t.by_issuer.map((s) => s.issuer), 'Всего'],
    rows: t.months.map((m, i) => [monthLabel(m), ...t.by_issuer.map((s) => s.counts[i]), t.by_issuer.reduce((a, s) => a + s.counts[i], 0)]),
  }
})

const yieldTrendOption = computed(() => {
  const t = data.value!.trend
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', valueFormatter: (v: number | null) => (v == null ? '—' : pct(v, 2)) },
    grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
    xAxis: categoryAxis(t.months.map(monthLabel), { boundaryGap: false }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' }, scale: true }),
    series: [
      {
        name: 'Медиана ориентира',
        type: 'line',
        data: t.median_yield,
        connectNulls: true,
        smooth: false,
        lineStyle: { width: 2, color: SERIES[0] },
        itemStyle: { color: SERIES[0], borderColor: '#fff', borderWidth: 2 },
        symbolSize: 8,
        areaStyle: { color: 'rgba(37,125,224,0.08)' },
      },
    ],
  }
})
const yieldTrendTable = computed(() => {
  const t = data.value!.trend
  return { columns: ['Месяц', 'Медиана, % год.'], rows: t.months.map((m, i) => [monthLabel(m), t.median_yield[i]]) }
})

// ---------------- yield boxplot
const boxRows = computed(() => [...(data.value?.yield_by_type ?? [])].sort((a, b) => a.box.median - b.box.median))
const boxOption = computed(() => ({
  textStyle,
  tooltip: {
    ...tooltipBase,
    formatter: (p: any) => {
      const r = boxRows.value[p.dataIndex]
      if (!r) return ''
      const b = r.box
      return `<b>${typeTitle(r.code)}</b><br/>выпусков с ориентиром: ${b.n}<br/>медиана: <b>${pct(b.median)}</b><br/>квартили: ${pct(b.q1)} – ${pct(b.q3)}<br/>мин–макс: ${pct(b.min)} – ${pct(b.max)}`
    },
  },
  grid: { left: 8, right: 24, top: 8, bottom: 8, containLabel: true },
  xAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
  yAxis: categoryAxis(boxRows.value.map((r) => `${r.short} (${r.box.n})`), { axisLabel: { color: INK_2, fontSize: 11, width: 190, overflow: 'truncate' } }),
  series: [
    {
      type: 'boxplot',
      boxWidth: [8, 18],
      itemStyle: { color: 'rgba(37,125,224,0.18)', borderColor: SERIES[0], borderWidth: 1.5 },
      data: boxRows.value.map((r) => [r.box.min, r.box.q1, r.box.median, r.box.q3, r.box.max]),
    },
  ],
}))
const boxTable = computed(() => ({
  columns: ['Вид', 'N', 'Мин', 'Q1', 'Медиана', 'Q3', 'Макс'],
  rows: boxRows.value.map((r) => [r.short, r.box.n, r.box.min, r.box.q1, r.box.median, r.box.q3, r.box.max]),
}))

// ---------------- scatter yield × tenor
const scatterOption = computed(() => {
  const pts = data.value!.yield_scatter
  const groups = [...new Set(pts.map((p) => p.issuer_group))].sort()
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const d = p.data.point
        return `<b>${d.label}</b><br/>${typeShort(d.product_type)}<br/>срок: ${years(d.tenor)} · доход: <b>${pct(d.yield)}</b>`
      },
    },
    legend: { ...legendBase, data: groups },
    grid: { left: 8, right: 24, top: 36, bottom: 30, containLabel: true },
    xAxis: valueAxis({
      name: 'срок, лет',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { color: INK_2, fontSize: 11 },
      splitLine: { show: false },
      axisLine: { show: true, lineStyle: { color: '#c2c2c2' } },
    }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    series: groups.map((g) => ({
      name: g,
      type: 'scatter',
      symbol: issuerSymbol(g),
      symbolSize: 10,
      itemStyle: { color: issuerColor(g), borderColor: '#fff', borderWidth: 1.5, opacity: 0.9 },
      emphasis: { scale: 1.6 },
      data: pts.filter((p) => p.issuer_group === g).map((p) => ({ value: [p.tenor, p.yield], point: p })),
    })),
  }
})
const scatterTable = computed(() => ({
  columns: ['Выпуск', 'Срок, лет', 'Доход, % год.'],
  rows: data.value!.yield_scatter.map((p) => [p.label, p.tenor, p.yield]),
}))
function onScatterClick(p: any) {
  if (p.data?.point?.id) router.push(`/market/products/${p.data.point.id}`)
}

// ---------------- asset classes / underlyings
function hbar(labels: string[], values: number[], extra: Record<string, unknown>[] = []) {
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 8, right: 36, top: 4, bottom: 4, containLabel: true },
    xAxis: valueAxis({ minInterval: 1, splitLine: { show: false }, axisLabel: { show: false } }),
    yAxis: categoryAxis(labels, { inverse: true, axisLabel: { color: INK_2, fontSize: 11, width: 210, overflow: 'truncate' } }),
    series: [
      {
        type: 'bar',
        name: 'Выпусков',
        barMaxWidth: 16,
        itemStyle: { color: SERIES[0], borderRadius: barEnd(true) },
        label: { show: true, position: 'right', color: '#191919', fontSize: 11 },
        data: values.map((v, i) => ({ value: v, ...(extra[i] ?? {}) })),
      },
    ],
  }
}
const assetOption = computed(() =>
  hbar(
    data.value!.asset_classes.map((a) => a.title),
    data.value!.asset_classes.map((a) => a.count),
    data.value!.asset_classes.map((a) => ({ code: a.value })),
  ),
)
const assetTable = computed(() => simpleTable(data.value!.asset_classes.map((a) => [a.title, a.count])))
function onAssetClick(p: any) {
  if (p.data?.code) apply({ ...filters.value, asset_class: [p.data.code] })
}

const topUnderlyings = computed(() => (data.value?.top_underlyings ?? []).slice(0, 15))
const underlyingOption = computed(() => {
  const opt: any = hbar(
    topUnderlyings.value.map((u) => (u.name && u.name !== u.code ? `${u.code} · ${u.name}` : u.code)),
    topUnderlyings.value.map((u) => u.count),
    topUnderlyings.value.map((u) => ({ code: u.code })),
  )
  opt.tooltip = {
    ...tooltipBase,
    formatter: (p: any) => {
      const u = topUnderlyings.value[p.dataIndex]
      return `<b>${u.code}</b> ${u.name}<br/>выпусков: <b>${u.count}</b><br/>эмитенты: ${u.issuers.join(', ')}<br/>медиана дохода: ${pct(u.median_yield)}`
    },
  }
  return opt
})
const underlyingTable = computed(() => ({
  columns: ['Актив', 'Выпусков', 'Эмитенты', 'Медиана дохода, %'],
  rows: data.value!.top_underlyings.map((u) => [`${u.code} · ${u.name}`, u.count, u.issuers.join(', '), u.median_yield]),
}))
function onUnderlyingClick(p: any) {
  if (p.data?.code) router.push(catalogLink({ underlying: [p.data.code] }))
}

function smallBar(labels: string[], values: number[], horizontal = true) {
  if (horizontal) return hbar(labels, values)
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 4, right: 4, top: 20, bottom: 4, containLabel: true },
    xAxis: categoryAxis(labels),
    yAxis: valueAxis({ minInterval: 1, axisLabel: { show: false }, splitLine: { show: false } }),
    series: [
      {
        type: 'bar',
        name: 'Выпусков',
        barMaxWidth: 26,
        itemStyle: { color: SERIES[0], borderRadius: barEnd(false) },
        label: { show: true, position: 'top', color: '#191919', fontSize: 11 },
        data: values,
      },
    ],
  }
}

const marginOption = computed(() => {
  const rows = data.value!.margins_by_issuer.filter((m) => m.valued)
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const m = rows[p.dataIndex]
        return `<b>${m.issuer}</b><br/>маржа: <b>${pct(m.median_margin_pa)} годовых</b> (${pct(m.median_margin_pct)} за срок)<br/>оценок: ${m.valued}`
      },
    },
    grid: { left: 8, right: 36, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    yAxis: categoryAxis(rows.map((m) => m.issuer), { inverse: true }),
    series: [
      {
        type: 'bar',
        barMaxWidth: 18,
        label: { show: true, position: 'right', color: '#191919', fontSize: 11, formatter: (p: any) => pct(p.value) },
        data: rows.map((m) => ({ value: m.median_margin_pa, itemStyle: { color: issuerColor(m.issuer), borderRadius: barEnd(true) } })),
      },
    ],
  }
})
</script>

<style scoped>
.kpis {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.grid {
  display: grid;
  gap: 16px;
  margin-bottom: 16px;
}
.g2 {
  grid-template-columns: repeat(auto-fit, minmax(480px, 1fr));
}
.g4 {
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
}
.block {
  margin-bottom: 16px;
}
.issuer-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
}
.clickable-rows :deep(tr) {
  cursor: pointer;
}
</style>
