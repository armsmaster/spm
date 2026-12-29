<template>
  <div v-loading="loading" class="dashboard">
    <FilterBar :model-value="filters" :facets="facets" @update:model-value="apply">
      <PeriodSelect :model-value="periodCode" :periods="periodList" @update:model-value="setPeriod" />
      <el-button @click="openCatalog"><el-icon><Grid /></el-icon>&nbsp;Открыть списком</el-button>
      <OrganizationColors domain="funds" />
    </FilterBar>

    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" class="block" />
    <el-alert
      v-if="data && data.as_of_counts.length > 1"
      type="warning"
      show-icon
      :closable="false"
      class="block"
      :title="`СЧА в выборке на разные даты: ${data.as_of_counts.map((x) => `${formatDate(x.date)} – ${x.funds} фондов`).join('; ')}`"
    />

    <el-empty v-if="data && !data.kpi.funds" description="Фондов в выборке нет">
      <el-button v-if="activeFilterCount(filters)" @click="apply(filtersFromQuery({}))">Сбросить фильтры</el-button>
      <el-button v-else-if="canUpload" type="primary" @click="$router.push('/data/funds/upload')">Загрузить Excel ОПИФ или БПИФ</el-button>
    </el-empty>

    <template v-else-if="data">
      <div class="period-note">
        Показатели за период <b>{{ periodTitle }}</b><template v-if="data.period?.start && data.period?.end">
          – с {{ formatDate(data.period.start) }} по {{ formatDate(data.period.end) }}</template>;
        СЧА – на {{ formatDate(data.as_of) }}. Доходность – с учётом выплат пайщикам, средняя – простая по фондам с данными.
        <router-link :to="PATHS.methodology">Как считаем</router-link>
      </div>

      <div class="kpis">
        <StatTile
          label="СЧА фондов в выборке"
          :value="money(k.nav_mln)"
          :hint="`фондов: ${k.funds} · УК: ${k.companies}`"
          :to="catalogLink()"
        />
        <StatTile
          label="Чистый приток за период"
          :value="money(k.flow_mln, { signed: true })"
          :hint="`приток у ${k.inflow_funds} фондов, отток у ${k.outflow_funds}`"
        />
        <StatTile label="Прибыль фондов за период" :value="money(k.profit_mln, { signed: true })" hint="ΔСЧА − приток + выплаты" />
        <StatTile
          label="Средняя доходность с выплатами"
          :value="pct(k.avg_return_total_pct)"
          :hint="`медиана ${pct(k.median_return_total_pct)} · фондов с данными: ${k.with_return}`"
        />
        <StatTile
          label="С отрицательной доходностью"
          :value="`${k.negative_return_funds} из ${k.with_return}`"
          hint="фондов за период"
        />
        <StatTile
          label="Выплаты пайщикам за период"
          :value="k.payout_funds ? money(k.payouts_mln) : '–'"
          :hint="`фондов с выплатой дохода: ${k.payout_funds} (оценка в рублях)`"
          :to="k.payout_funds ? catalogLink({ has_payouts: 'true' }) : undefined"
        />
        <StatTile label="Средний TER" :value="pct(k.avg_ter_pct)" :hint="`медиана ${pct(k.median_ter_pct)} · % в год`" />
        <StatTile
          label="Доля трёх крупнейших УК"
          :value="pct(k.top3_share_pct, 1)"
          :hint="k.top3.join(', ')"
          :to="PATHS.companies"
        />
      </div>

      <div class="grid g2">
        <ChartCard
          title="Где деньги: СЧА по классам активов"
          :subtitle="`На ${formatDate(data.as_of)}, млрд руб.; подпись – доля в выборке. Клик – отфильтровать по классу`"
          :empty="!classesByNav.length"
          :table="classTable"
        >
          <EChart :option="classNavOption" :height="`${barsHeight(classesByNav.length)}px`" @item-click="onClassClick" />
        </ChartCard>
        <ChartCard
          title="Куда идут деньги: приток по классам"
          :subtitle="`За период «${periodTitle}», млрд руб.: синий – приток, красный – отток`"
          :empty="!classesByNav.some((c) => c.flow_mln !== null)"
          :table="classTable"
        >
          <EChart :option="classFlowOption" :height="`${barsHeight(classesByNav.length)}px`" @item-click="onClassClick" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Приток и отток по классам"
          :subtitle="`${historyBy === 'quarter' ? 'По кварталам' : 'По годам'}, млрд руб. Нынешняя выборка фондов: закрытые и выпавшие из неё фонды не учтены`"
          :empty="!history.codes.length"
          :table="flowHistoryTable"
        >
          <template #actions>
            <el-radio-group v-model="historyBy" size="small">
              <el-radio-button value="quarter">Кварталы</el-radio-button>
              <el-radio-button value="year">Годы</el-radio-button>
            </el-radio-group>
          </template>
          <EChart :option="flowHistoryOption" height="320px" />
        </ChartCard>
        <ChartCard
          title="СЧА по классам на конец квартала"
          subtitle="Млрд руб., по фондам с данными за квартал (их число – в подсказке). Нынешняя выборка фондов"
          :empty="!data.quarters.codes.length"
          :table="navHistoryTable"
        >
          <EChart :option="navHistoryOption" height="320px" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Медианная доходность по классам"
          :subtitle="`С учётом выплат, % за ${historyBy === 'quarter' ? 'квартал' : 'год (текущий год – с начала года)'}`"
          :empty="!history.codes.length"
          :table="returnHistoryTable"
        >
          <EChart :option="returnHistoryOption" height="300px" />
        </ChartCard>
        <ChartCard
          title="Разброс доходности внутри классов"
          :subtitle="`За период «${periodTitle}», % с учётом выплат: медиана, половина фондов в рамке, мин – макс`"
          :empty="!returnBoxes.length"
          :table="boxTable(returnBoxes, 'Доходность, %')"
        >
          <EChart :option="boxOption(returnBoxes, '%')" :height="`${barsHeight(returnBoxes.length, 44)}px`" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Расходы и результат"
          :subtitle="`Точка – фонд: TER, % в год, и доходность за «${periodTitle}». Клик – карточка фонда`"
          :empty="!data.scatter.length"
          :table="scatterTable"
        >
          <template #actions>
            <el-select v-model="scatterClass" size="small" class="scatter-sel" placeholder="Выделить класс" clearable>
              <el-option v-for="c in data.by_class" :key="c.code" :label="c.title" :value="c.code" />
            </el-select>
          </template>
          <EChart :option="scatterOption" height="340px" @item-click="onFundClick" />
        </ChartCard>
        <ChartCard
          title="Сколько стоит управление: TER по классам"
          subtitle="Суммарные расходы фонда, % в год: медиана, половина фондов в рамке, мин – макс"
          :empty="!terBoxes.length"
          :table="boxTable(terBoxes, 'TER, %')"
        >
          <EChart :option="boxOption(terBoxes, '%')" :height="`${barsHeight(terBoxes.length, 44)}px`" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Крупнейшие притоки"
          :subtitle="`За период «${periodTitle}», млрд руб. Клик – карточка фонда`"
          :empty="!data.top_inflows.length"
          :table="fundTable(data.top_inflows)"
        >
          <EChart :option="fundBars(data.top_inflows)" :height="`${barsHeight(data.top_inflows.length)}px`" @item-click="onFundClick" />
        </ChartCard>
        <ChartCard
          title="Крупнейшие оттоки"
          :subtitle="`За период «${periodTitle}», млрд руб. Клик – карточка фонда`"
          :empty="!data.top_outflows.length"
          :table="fundTable(data.top_outflows)"
        >
          <EChart :option="fundBars(data.top_outflows)" :height="`${barsHeight(data.top_outflows.length)}px`" @item-click="onFundClick" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard title="Лучшая доходность" :subtitle="`За период «${periodTitle}», с учётом выплат`" :empty="!data.best.length">
          <FundPointsTable :rows="data.best" @open="(id) => $router.push(PATHS.fund(id))" />
        </ChartCard>
        <ChartCard title="Худшая доходность" :subtitle="`За период «${periodTitle}», с учётом выплат`" :empty="!data.worst.length">
          <FundPointsTable :rows="data.worst" @open="(id) => $router.push(PATHS.fund(id))" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard
          title="Крупнейшие управляющие компании"
          :subtitle="`СЧА по классам активов, млрд руб.; ${TOP_COMPANIES} крупнейших. Клик – фонды УК`"
          :empty="!data.by_company.length"
          :table="companyTable"
        >
          <EChart :option="companyOption" :height="`${barsHeight(topCompanies.length, 30)}px`" @item-click="onCompanyClick" />
        </ChartCard>
        <ChartCard
          title="Приток по управляющим компаниям"
          :subtitle="`За период «${periodTitle}», млрд руб.; ${TOP_COMPANIES} УК с наибольшим притоком или оттоком`"
          :empty="!companiesByFlow.length"
          :table="companyTable"
        >
          <EChart :option="companyFlowOption" :height="`${barsHeight(companiesByFlow.length, 30)}px`" @item-click="onCompanyClick" />
        </ChartCard>
      </div>

      <div class="grid g2">
        <ChartCard title="Размер фондов" subtitle="Число фондов по СЧА" :table="simpleTable(data.nav_buckets.map((x) => [x.bucket, x.count, Math.round(x.nav_mln)]), ['СЧА', 'Фондов', 'СЧА, млн руб.'])">
          <EChart :option="smallBars(data.nav_buckets.map((x) => x.bucket), data.nav_buckets.map((x) => x.count), true)" height="210px" />
        </ChartCard>
        <ChartCard title="TER, % в год" subtitle="Число фондов" :table="simpleTable(data.ter_buckets.map((x) => [x.bucket, x.count]))">
          <EChart :option="smallBars(data.ter_buckets.map((x) => x.bucket), data.ter_buckets.map((x) => x.count), true)" height="210px" />
        </ChartCard>
        <ChartCard title="Выплаты дохода" subtitle="Число фондов" :table="simpleTable(data.payout_policy.map((x) => [x.title, x.count, Math.round(x.nav_mln)]), ['Выплаты', 'Фондов', 'СЧА, млн руб.'])">
          <EChart :option="smallBars(data.payout_policy.map((x) => x.title), data.payout_policy.map((x) => x.count), false, true)" height="210px" />
        </ChartCard>
        <ChartCard title="Стиль управления" subtitle="Число фондов" :table="simpleTable(data.management_style.map((x) => [x.title, x.count, Math.round(x.nav_mln)]), ['Стиль', 'Фондов', 'СЧА, млн руб.'])">
          <EChart :option="smallBars(data.management_style.map((x) => x.title), data.management_style.map((x) => x.count), false, true)" height="210px" />
        </ChartCard>
      </div>

      <p class="disclaimer">
        Материал не является инвестиционной рекомендацией. Доходность в прошлом не гарантирует доходности в будущем.
        Источники цифр – в карточках фондов (вкладка «Качество данных»).
      </p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { getPlatform } from '@spm/platform'

import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { api, type Box, type Dashboard, type Facets, type FundPoint, type GroupStats } from '../api'
import {
  barEnd, blnTick, categoryAxis, classColor, className, companyColor, INK, INK_2, legendBase, MUTED, NEGATIVE, POSITIVE,
  esc, quarterAxisLabel, SERIES, signColor, signedGap, textStyle, tooltipBase, valueAxis,
} from '../charts'
import ChartCard from '@spm/platform/src/components/ChartCard.vue'
import OrganizationColors from '@spm/platform/src/components/OrganizationColors.vue'
import EChart from '@spm/platform/src/components/EChart.vue'
import FilterBar from '../components/FilterBar.vue'
import FundPointsTable from '../components/FundPointsTable.vue'
import PeriodSelect from '../components/PeriodSelect.vue'
import StatTile from '@spm/platform/src/components/StatTile.vue'
import { activeFilterCount, filtersFromQuery, toApiQuery, toRouteQuery, useFilters, type Filters } from '../filters'
import { fixed, formatDate, mln, money, pct, sbln, smln } from '../format'
import { PATHS } from '../paths'
import { loadReference, title } from '../ref'

const TOP_COMPANIES = 12
const ORDINAL = ['#84b9f3', '#519ced', '#257de0', '#1b64be', '#0f4a96', '#0e3d7e'] // ordinal ramp: light end ≥ 2:1

const canUpload = getPlatform().canWrite('funds')
const router = useRouter()
const { filters, period, apply, setPeriod } = useFilters()
const data = ref<Dashboard | null>(null)
const facets = ref<Facets | null>(null)
const loading = ref(false)
const error = ref('')
const historyBy = ref<'quarter' | 'year'>('quarter')
const scatterClass = ref<string | null>(null)

const k = computed(() => data.value!.kpi)
const periodCode = computed(() => period.value ?? data.value?.period?.code ?? null)
const periodList = computed(() => data.value?.periods ?? facets.value?.periods ?? [])
const periodTitle = computed(() => data.value?.period?.title ?? periodCode.value ?? '')

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadReference()
    data.value = await api.dashboard({ ...toApiQuery(filters.value), period: period.value })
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

function catalogLink(extra: Partial<Filters> = {}) {
  const q: Record<string, string | string[]> = toRouteQuery({ ...filters.value, ...extra })
  if (periodCode.value) q.period = periodCode.value
  return { path: PATHS.catalog, query: q }
}
function openCatalog() {
  router.push(catalogLink())
}

const barsHeight = (n: number, per = 34) => Math.max(200, n * per + 56)
const blnLabel = (v: number | null | undefined) => (v === null || v === undefined ? '–' : fixed(v / 1000, 1))

function simpleTable(rows: Array<Array<string | number | null>>, columns = ['', 'Фондов']) {
  return { columns, rows }
}

// ---------------- classes: where the money is and where it goes
const classesByNav = computed(() => [...(data.value?.by_class ?? [])].sort((a, b) => (b.nav_mln ?? 0) - (a.nav_mln ?? 0)))

const classTable = computed(() => ({
  columns: ['Класс активов', 'Фондов', 'СЧА, млн руб.', 'Доля, %', 'Приток, млн руб.', 'Прибыль, млн руб.', 'Доходность средняя, %', 'Медиана, %', 'TER средний, %'],
  rows: classesByNav.value.map((c) => [
    c.title, c.funds, mln(c.nav_mln), fixed(c.nav_share_pct, 1), smln(c.flow_mln), smln(c.profit_mln),
    fixed(c.avg_return_total_pct, 2), fixed(c.median_return_total_pct, 2), fixed(c.avg_ter_pct, 2),
  ]),
}))

const classNavOption = computed(() => {
  const rows = classesByNav.value
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const c = rows[p.dataIndex]
        return `<b>${esc(c.title)}</b><br/>СЧА: <b>${money(c.nav_mln)}</b> (${pct(c.nav_share_pct, 1)})<br/>фондов: ${c.funds}`
      },
    },
    grid: { left: 8, right: 96, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    yAxis: categoryAxis(rows.map((c) => className(c.code, c.title)), { inverse: true }),
    series: [
      {
        type: 'bar',
        barMaxWidth: 20,
        label: {
          show: true,
          position: 'right',
          color: INK,
          fontSize: 11,
          formatter: (p: any) => `${blnLabel(rows[p.dataIndex].nav_mln)} · ${pct(rows[p.dataIndex].nav_share_pct, 0)}`,
        },
        data: rows.map((c) => ({ value: c.nav_mln, code: c.code, itemStyle: { color: classColor(c.code), borderRadius: barEnd(true) } })),
      },
    ],
  }
})

const classFlowOption = computed(() => {
  const rows = classesByNav.value
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const c = rows[p.dataIndex]
        return `<b>${esc(c.title)}</b><br/>чистый приток: <b>${money(c.flow_mln, { signed: true })}</b><br/>приток у ${c.inflow_funds} фондов, отток у ${c.outflow_funds}`
      },
    },
    grid: { left: 8, right: 16, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ boundaryGap: signedGap(rows.map((c) => c.flow_mln)), axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    yAxis: categoryAxis(rows.map((c) => className(c.code, c.title)), { inverse: true }),
    series: [
      {
        type: 'bar',
        barMaxWidth: 20,
        label: {
          show: true,
          position: 'right',
          color: INK,
          fontSize: 11,
          formatter: (p: any) => smlnBln(rows[p.dataIndex].flow_mln),
        },
        data: rows.map((c) => ({
          value: c.flow_mln,
          code: c.code,
          itemStyle: { color: signColor(c.flow_mln), borderRadius: barEnd(true, (c.flow_mln ?? 0) < 0) },
          label: { position: (c.flow_mln ?? 0) < 0 ? 'left' : 'right' },
        })),
      },
    ],
  }
})

const smlnBln = sbln

function onClassClick(p: any) {
  const code = p.data?.code
  if (code) apply({ ...filters.value, asset_class: [code] })
}

// ---------------- history (quarters / years)
const history = computed(() => (historyBy.value === 'quarter' ? data.value!.quarters : data.value!.years))

const flowHistoryOption = computed(() => {
  const h = history.value
  const series = h.flow_by_class.filter((s) => s.values.some((v) => v !== null))
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (items: any[]) => {
        const i = items[0]?.dataIndex ?? 0
        const lines = items
          .filter((it) => it.value !== null && it.value !== undefined)
          .map((it) => `${it.marker}${esc(it.seriesName)}: <b>${smln(it.value)}</b> млн`)
        return `<b>${esc(h.titles[i])}</b><br/>${lines.join('<br/>')}<br/>Итого: <b>${smln(h.flow_total[i])}</b> млн руб.`
      },
    },
    legend: { ...legendBase, type: 'scroll', data: series.map((s) => className(s.code, s.title)) },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    xAxis: categoryAxis(h.titles, { axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    series: series.map((s) => ({
      name: className(s.code, s.title),
      type: 'bar',
      stack: 'flow',
      stackStrategy: 'samesign',
      barMaxWidth: 34,
      itemStyle: { color: classColor(s.code), borderColor: '#fff', borderWidth: 1 },
      emphasis: { focus: 'series' },
      data: s.values,
    })),
  }
})

const flowHistoryTable = computed(() => {
  const h = history.value
  return {
    columns: ['Период', ...h.flow_by_class.map((s) => s.title), 'Итого, млн руб.'],
    rows: h.titles.map((t, i) => [t, ...h.flow_by_class.map((s) => smln(s.values[i])), smln(h.flow_total[i])]),
  }
})

const navHistoryOption = computed(() => {
  const h = data.value!.quarters
  const series = h.nav_by_class.filter((s) => s.values.some((v) => v !== null))
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (items: any[]) => {
        const i = items[0]?.dataIndex ?? 0
        const lines = items
          .filter((it) => it.value !== null && it.value !== undefined)
          .map((it) => `${it.marker}${esc(it.seriesName)}: <b>${money(it.value)}</b>`)
        return `<b>${esc(h.titles[i])}</b><br/>${lines.join('<br/>')}<br/>Итого: <b>${money(h.nav_total[i])}</b><br/>фондов с данными: ${h.funds_with_data[i]}`
      },
    },
    legend: { ...legendBase, type: 'scroll', data: series.map((s) => className(s.code, s.title)) },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    xAxis: categoryAxis(h.titles, { axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    series: series.map((s) => ({
      name: className(s.code, s.title),
      type: 'bar',
      stack: 'nav',
      barMaxWidth: 34,
      itemStyle: { color: classColor(s.code), borderColor: '#fff', borderWidth: 1 },
      emphasis: { focus: 'series' },
      data: s.values,
    })),
  }
})

const navHistoryTable = computed(() => {
  const h = data.value!.quarters
  return {
    columns: ['Квартал', ...h.nav_by_class.map((s) => s.title), 'Итого, млн руб.', 'Фондов с данными'],
    rows: h.titles.map((t, i) => [t, ...h.nav_by_class.map((s) => mln(s.values[i])), mln(h.nav_total[i]), h.funds_with_data[i]]),
  }
})

const returnHistoryOption = computed(() => {
  const h = history.value
  const series = h.median_return_by_class.filter((s) => s.values.some((v) => v !== null))
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', valueFormatter: (v: number | null) => (v == null ? '–' : pct(v, 2)) },
    legend: { ...legendBase, type: 'scroll', data: series.map((s) => className(s.code, s.title)) },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    xAxis: categoryAxis(h.titles, { boundaryGap: false, axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    series: series.map((s) => ({
      name: className(s.code, s.title),
      type: 'line',
      data: s.values,
      connectNulls: false,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { width: 2, color: classColor(s.code) },
      itemStyle: { color: classColor(s.code), borderColor: '#fff', borderWidth: 2 },
      emphasis: { focus: 'series' },
    })),
  }
})

const returnHistoryTable = computed(() => {
  const h = history.value
  return {
    columns: ['Период', ...h.median_return_by_class.map((s) => `${s.title}, %`)],
    rows: h.titles.map((t, i) => [t, ...h.median_return_by_class.map((s) => fixed(s.values[i], 2))]),
  }
})

// ---------------- distributions inside classes (box plots)
type BoxRow = { code: string; title: string; box: Box | null }
const returnBoxes = computed<BoxRow[]>(() => (data.value?.return_box_by_class ?? []).filter((b) => b.box))
const terBoxes = computed<BoxRow[]>(() => (data.value?.ter_box_by_class ?? []).filter((b) => b.box))

function boxOption(rows: BoxRow[], unit: string) {
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const b = rows[p.dataIndex].box!
        return `<b>${esc(rows[p.dataIndex].title)}</b> · фондов: ${b.n}<br/>макс: ${fixed(b.max, 2)}${unit}<br/>3-й квартиль: ${fixed(b.q3, 2)}${unit}<br/>` +
          `<b>медиана: ${fixed(b.median, 2)}${unit}</b><br/>1-й квартиль: ${fixed(b.q1, 2)}${unit}<br/>мин: ${fixed(b.min, 2)}${unit}<br/>среднее: ${fixed(b.mean, 2)}${unit}`
      },
    },
    grid: { left: 8, right: 24, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: `{value}${unit}` }, scale: true }),
    yAxis: categoryAxis(rows.map((r) => className(r.code, r.title)), { inverse: true }),
    series: [
      {
        type: 'boxplot',
        boxWidth: [8, 20],
        data: rows.map((r) => ({
          value: [r.box!.min, r.box!.q1, r.box!.median, r.box!.q3, r.box!.max],
          itemStyle: { color: classColor(r.code) + '33', borderColor: classColor(r.code), borderWidth: 1.5 },
        })),
      },
    ],
  }
}

function boxTable(rows: BoxRow[], what: string) {
  return {
    columns: ['Класс активов', 'Фондов', `${what}: мин`, '1-й квартиль', 'Медиана', '3-й квартиль', 'Макс', 'Среднее'],
    rows: rows.map((r) => [r.title, r.box!.n, fixed(r.box!.min, 2), fixed(r.box!.q1, 2), fixed(r.box!.median, 2), fixed(r.box!.q3, 2), fixed(r.box!.max, 2), fixed(r.box!.mean, 2)]),
  }
}

// ---------------- TER × return (emphasis: one class highlighted, the rest gray)
const scatterOption = computed(() => {
  const pts = data.value!.scatter
  const hl = scatterClass.value
  const mk = (rows: FundPoint[], color: string, z: number, name: string) => ({
    name,
    type: 'scatter',
    z,
    symbolSize: 9,
    itemStyle: { color, borderColor: '#fff', borderWidth: 1, opacity: 0.9 },
    emphasis: { scale: 1.6 },
    data: rows.map((f) => ({ value: [f.ter_pct, f.return_total_pct], fund: f })),
  })
  const series = hl
    ? [mk(pts.filter((f) => f.asset_class !== hl), MUTED, 1, 'Другие классы'), mk(pts.filter((f) => f.asset_class === hl), SERIES[0], 2, title('asset_classes', hl))]
    : [mk(pts, SERIES[0], 2, 'Фонды')]
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const f: FundPoint = p.data.fund
        return `<b>${esc(f.name)}</b><br/>${esc(f.management_company)} · ${esc(title('asset_classes', f.asset_class))}<br/>TER: <b>${pct(f.ter_pct)}</b> · доходность: <b>${pct(f.return_total_pct)}</b><br/>СЧА: ${money(f.nav_mln)}`
      },
    },
    legend: hl ? { ...legendBase, data: series.map((s) => s.name) } : undefined,
    grid: { left: 8, right: 24, top: hl ? 32 : 12, bottom: 28, containLabel: true },
    xAxis: valueAxis({ name: 'TER, % в год', nameLocation: 'middle', nameGap: 26, scale: true, axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    yAxis: valueAxis({ scale: true, axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    series,
  }
})

const scatterTable = computed(() => ({
  columns: ['Фонд', 'УК', 'Класс', 'TER, %', 'Доходность, %', 'СЧА, млн руб.'],
  rows: [...data.value!.scatter]
    .sort((a, b) => (b.return_total_pct ?? 0) - (a.return_total_pct ?? 0))
    .map((f) => [f.name, f.management_company, title('asset_classes', f.asset_class), fixed(f.ter_pct, 2), fixed(f.return_total_pct, 2), mln(f.nav_mln)]),
}))

function onFundClick(p: any) {
  const id = p.data?.fund?.id ?? p.data?.id
  if (id) router.push(PATHS.fund(id))
}

// ---------------- top flows (ranked bars; color = sign)
function fundBars(rows: FundPoint[]) {
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const f = rows[p.dataIndex]
        return `<b>${esc(f.name)}</b><br/>${esc(f.management_company)} · ${esc(title('asset_classes', f.asset_class))}<br/>приток: <b>${smln(f.flow_mln)} млн руб.</b><br/>СЧА: ${money(f.nav_mln)}`
      },
    },
    grid: { left: 8, right: 16, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ boundaryGap: signedGap(rows.map((f) => f.flow_mln)), axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    yAxis: categoryAxis(rows.map((f) => f.name), { inverse: true, axisLabel: { color: INK_2, fontSize: 11, width: 230, overflow: 'truncate' } }),
    series: [
      {
        type: 'bar',
        barMaxWidth: 18,
        label: { show: true, color: INK, fontSize: 11, formatter: (p: any) => sbln(rows[p.dataIndex].flow_mln) },
        data: rows.map((f) => ({
          value: f.flow_mln,
          id: f.id,
          itemStyle: { color: signColor(f.flow_mln), borderRadius: barEnd(true, (f.flow_mln ?? 0) < 0) },
          label: { position: (f.flow_mln ?? 0) < 0 ? 'left' : 'right' },
        })),
      },
    ],
  }
}

function fundTable(rows: FundPoint[]) {
  return {
    columns: ['Фонд', 'УК', 'Класс', 'Приток, млн руб.', 'СЧА, млн руб.', 'Доходность, %'],
    rows: rows.map((f) => [f.name, f.management_company, title('asset_classes', f.asset_class), smln(f.flow_mln), mln(f.nav_mln), fixed(f.return_total_pct, 2)]),
  }
}

// ---------------- management companies
const classOrder = computed(() => (data.value?.by_class ?? []).map((c) => c.code))
const topCompanies = computed(() => (data.value?.by_company ?? []).slice(0, TOP_COMPANIES))

// Preserve the asset-class and inflow/outflow encodings on the bars.
function companyAxis(rows: Array<{ company: string }>) {
  const names = rows.map((row) => row.company)
  return categoryAxis(names, {
    inverse: true,
    axisLabel: {
      color: INK_2, fontSize: 11, width: 180, overflow: 'truncate',
      rich: Object.fromEntries(names.map((name, i) => ['company' + i, { color: companyColor(name), fontSize: 14 }])),
      formatter: (name: string, i: number) => '{company' + i + '|●} ' + name,
    },
  })
}

const companyOption = computed(() => {
  const rows = topCompanies.value
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (items: any[]) => {
        const c = rows[items[0]?.dataIndex ?? 0]
        const lines = items.filter((it) => it.value).map((it) => `${it.marker}${esc(it.seriesName)}: ${money(it.value)}`)
        return `<b>${esc(c.company)}</b> · фондов: ${c.funds}<br/>${lines.join('<br/>')}<br/>Всего: <b>${money(c.nav_mln)}</b> (${pct(c.nav_share_pct, 1)} выборки)`
      },
    },
    legend: { ...legendBase, type: 'scroll', data: classOrder.value.map((c) => className(c, title('asset_classes', c))) },
    grid: { left: 8, right: 24, top: 32, bottom: 8, containLabel: true },
    xAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    yAxis: companyAxis(rows),
    series: classOrder.value.map((code) => ({
      name: className(code, title('asset_classes', code)),
      type: 'bar',
      stack: 'nav',
      barMaxWidth: 18,
      itemStyle: { color: classColor(code), borderColor: '#fff', borderWidth: 1 },
      emphasis: { focus: 'series' },
      data: rows.map((c) => ({ value: c.classes[code] ?? null, company: c.company })),
    })),
  }
})

const companiesByFlow = computed(() =>
  [...(data.value?.by_company ?? [])]
    .filter((c) => c.flow_mln !== null && c.flow_mln !== 0)
    .sort((a, b) => Math.abs(b.flow_mln ?? 0) - Math.abs(a.flow_mln ?? 0))
    .slice(0, TOP_COMPANIES)
    .sort((a, b) => (b.flow_mln ?? 0) - (a.flow_mln ?? 0)),
)

const companyFlowOption = computed(() => {
  const rows = companiesByFlow.value
  return {
    textStyle,
    tooltip: {
      ...tooltipBase,
      formatter: (p: any) => {
        const c = rows[p.dataIndex]
        return `<b>${esc(c.company)}</b><br/>чистый приток: <b>${money(c.flow_mln, { signed: true })}</b><br/>приток у ${c.inflow_funds} фондов, отток у ${c.outflow_funds}`
      },
    },
    grid: { left: 8, right: 16, top: 8, bottom: 8, containLabel: true },
    xAxis: valueAxis({ boundaryGap: signedGap(rows.map((c) => c.flow_mln)), axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    yAxis: companyAxis(rows),
    series: [
      {
        type: 'bar',
        barMaxWidth: 18,
        label: { show: true, color: INK, fontSize: 11, formatter: (p: any) => smlnBln(rows[p.dataIndex].flow_mln) },
        data: rows.map((c) => ({
          value: c.flow_mln,
          company: c.company,
          itemStyle: { color: (c.flow_mln ?? 0) < 0 ? NEGATIVE : POSITIVE, borderRadius: barEnd(true, (c.flow_mln ?? 0) < 0) },
          label: { position: (c.flow_mln ?? 0) < 0 ? 'left' : 'right' },
        })),
      },
    ],
  }
})

const companyTable = computed(() => ({
  columns: ['УК', 'Фондов', 'СЧА, млн руб.', 'Доля, %', 'Приток, млн руб.', 'Прибыль, млн руб.', 'Доходность средняя, %', 'TER средний, %'],
  rows: (data.value?.by_company ?? []).map((c: GroupStats & { company: string }) => [
    c.company, c.funds, mln(c.nav_mln), fixed(c.nav_share_pct, 1), smln(c.flow_mln), smln(c.profit_mln), fixed(c.avg_return_total_pct, 2), fixed(c.avg_ter_pct, 2),
  ]),
}))

function onCompanyClick(p: any) {
  const company = p.data?.company
  if (company) router.push(catalogLink({ management_company: [company] }))
}

// ---------------- small distributions
/** Counts of funds: ordinal buckets (size, TER) as a histogram, nominal groups as horizontal bars. */
function smallBars(labels: string[], values: number[], ordinal = false, horizontal = false) {
  const categories = categoryAxis(
    labels,
    horizontal
      ? { inverse: true, axisLabel: { color: INK_2, fontSize: 11, width: 170, overflow: 'truncate' } }
      : { axisLabel: { color: INK_2, fontSize: 11, interval: 0, width: 84, overflow: 'break' } },
  )
  const counts = valueAxis({ minInterval: 1, axisLabel: { show: false }, splitLine: { show: false } })
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 8, right: horizontal ? 40 : 8, top: horizontal ? 8 : 20, bottom: 8, containLabel: true },
    xAxis: horizontal ? counts : categories,
    yAxis: horizontal ? categories : counts,
    series: [
      {
        type: 'bar',
        name: 'Фондов',
        barMaxWidth: 26,
        label: { show: true, position: horizontal ? 'right' : 'top', color: INK, fontSize: 11 },
        data: values.map((v, i) => ({
          value: v,
          itemStyle: { color: ordinal ? ORDINAL[Math.min(i, ORDINAL.length - 1)] : SERIES[0], borderRadius: barEnd(horizontal) },
        })),
      },
    ],
  }
}
</script>

<style scoped>
.kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
@media (max-width: 1100px) {
  .kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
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
.period-note {
  font-size: 13px;
  color: #555;
  margin: -6px 0 12px;
  line-height: 1.5;
}
.period-note a {
  color: var(--el-color-primary);
  text-decoration: none;
  margin-left: 4px;
}
.scatter-sel {
  width: 190px;
}
.disclaimer {
  font-size: 12px;
  color: #888;
  margin: 8px 0 24px;
}
</style>
