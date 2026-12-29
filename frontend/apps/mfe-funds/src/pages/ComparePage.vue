<template>
  <div v-loading="loading">
    <div class="page-toolbar">
      <span class="muted">Фондов в сравнении: {{ items.length }} (до {{ COMPARE_MAX }}). Добавляйте их галочкой в каталоге или кнопкой в карточке.</span>
      <div class="spacer" />
      <PeriodSelect :model-value="periodCode" :periods="periods" @update:model-value="setPeriod" />
      <el-switch v-model="onlyDiff" active-text="Только различия" />
      <el-button :disabled="!items.length" @click="clear">Очистить</el-button>
    </div>
    <el-empty v-if="!loading && !items.length" description="Нет фондов для сравнения">
      <el-button type="primary" @click="$router.push(PATHS.catalog)">Перейти в каталог</el-button>
    </el-empty>
    <template v-else>
      <ChartCard
        v-if="items.length"
        title="Доходность по кварталам"
        subtitle="% за квартал с учётом выплат (у фондов без выплат – доходность пая)"
        :empty="!quarterCodes.length"
        :table="quarterTable"
        class="chart"
      >
        <EChart :option="quarterOption" height="300px" />
      </ChartCard>
      <div class="wrap">
        <table class="cmp">
          <thead>
            <tr>
              <th class="attr" />
              <th v-for="(f, i) in items" :key="f.id">
                <div class="ph">
                  <span class="dot" :style="{ background: SERIES[i] }" />
                  <div class="ph-text">
                    <router-link :to="PATHS.fund(f.id)">{{ f.name }}</router-link>
                    <div class="muted"><span class="dot" :style="{ background: companyColor(f.management_company) }" /> {{ f.management_company }}</div>
                  </div>
                  <el-button text size="small" @click="remove(f.id)"><el-icon><Close /></el-icon></el-button>
                </div>
              </th>
            </tr>
          </thead>
          <tbody>
            <template v-for="g in visibleGroups" :key="g.title">
              <tr class="group"><td :colspan="items.length + 1">{{ g.title }}</td></tr>
              <tr v-for="r in g.rows" :key="r.label" :class="{ diff: r.diff }">
                <td class="attr">{{ r.label }}</td>
                <td v-for="(v, i) in r.values" :key="i" :class="{ long: r.long, best: r.best.includes(i) }">{{ v }}</td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <p class="note">Жирным – лучшее значение в строке: наибольшее для доходности, СЧА и притока, наименьшее для расходов.</p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, type CardPeriod, type FundDetail, type PeriodInfo } from '../api'
import { categoryAxis, companyColor, INK_2, legendBase, quarterAxisLabel, SERIES, textStyle, tooltipBase, valueAxis } from '../charts'
import { compare, COMPARE_MAX } from '../compare'
import ChartCard from '@spm/platform/src/components/ChartCard.vue'
import EChart from '@spm/platform/src/components/EChart.vue'
import PeriodSelect from '../components/PeriodSelect.vue'
import { DASH, fixed, formatDate, money, pct, smln } from '../format'
import { periodName } from '../labels'
import { PATHS } from '../paths'
import { fundTypeShort, loadReference, title } from '../ref'

const route = useRoute()
const router = useRouter()
const items = ref<FundDetail[]>([])
const periods = ref<PeriodInfo[]>([])
const loading = ref(false)
const onlyDiff = ref(false)
const periodCode = ref<string | null>((route.query.period as string) || null)

async function load() {
  loading.value = true
  try {
    await loadReference()
    if (!periods.value.length) {
      const res = await api.periods({})
      periods.value = res.items
      if (!periodCode.value) periodCode.value = res.default
    }
    const ids = [...compare.ids]
    const res = await Promise.allSettled(ids.map((id) => api.fund(id, periodCode.value)))
    items.value = res.filter((r): r is PromiseFulfilledResult<FundDetail> => r.status === 'fulfilled').map((r) => r.value)
    // forget only funds that no longer exist (404); keep the others for the next try if the server failed
    const reason = (i: number) => (res[i].status === 'rejected' ? (res[i] as PromiseRejectedResult).reason : null)
    const gone = new Set(ids.filter((_, i) => reason(i)?.status === 404))
    if (gone.size) compare.ids.splice(0, compare.ids.length, ...compare.ids.filter((id) => !gone.has(id)))
    const failed = ids.map((_, i) => reason(i)).filter((e) => e && e.status !== 404)
    if (failed.length) ElMessage.error(`Не удалось загрузить ${failed.length} из ${ids.length} фондов: ${failed[0]?.message ?? 'ошибка сервера'}. Обновите страницу позже.`)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function setPeriod(code: string) {
  periodCode.value = code
  router.replace({ query: { ...route.query, period: code } })
  load()
}

function remove(id: string) {
  compare.ids.splice(compare.ids.indexOf(id), 1)
  items.value = items.value.filter((f) => f.id !== id)
}
function clear() {
  compare.ids.splice(0)
  items.value = []
}

function periodOf(f: FundDetail, code: string | null): CardPeriod | null {
  return code ? f.periods.find((p) => p.code === code) ?? null : null
}
function total(f: FundDetail, p: CardPeriod | null): number | null {
  if (!p) return null
  if (p.return_total_pct != null) return p.return_total_pct
  return f.payout_policy === 'none' ? p.return_unit_pct ?? null : null
}

interface Row {
  label: string
  values: string[]
  diff: boolean
  long?: boolean
  best: number[]
}

function row(label: string, get: (f: FundDetail) => string, opts: { long?: boolean; maxOf?: (f: FundDetail) => number | null | undefined; minOf?: (f: FundDetail) => number | null | undefined } = {}): Row {
  const values = items.value.map(get)
  let best: number[] = []
  const metric = opts.maxOf ?? opts.minOf
  if (metric && items.value.length > 1) {
    const nums = items.value.map((f) => metric(f))
    const valid = nums.filter((x): x is number => x !== null && x !== undefined)
    if (valid.length > 1) {
      const target = opts.maxOf ? Math.max(...valid) : Math.min(...valid)
      best = nums.map((x, i) => (x === target ? i : -1)).filter((i) => i >= 0)
    }
  }
  return { label, values, diff: new Set(values).size > 1, long: opts.long, best }
}

/** Calendar years and trailing periods present in any compared fund, newest first. */
const returnCodes = computed(() => {
  const codes = new Set<string>()
  for (const f of items.value) for (const p of f.periods) if (p.kind === 'year' || p.kind === 'trailing') codes.add(p.code)
  const all = periods.value.map((p) => p.code).filter((c) => codes.has(c))
  const years = all.filter((c) => /^\d{4}$/.test(c)).reverse()
  const trailing = all.filter((c) => /M$/.test(c))
  return [...trailing, ...years]
})

const periodLabel = (code: string) => periods.value.find((p) => p.code === code)?.title ?? periodName(code)

const groups = computed(() => {
  const sel = periodCode.value
  const selTitle = sel ? periodLabel(sel) : ''
  return [
    {
      title: 'Фонд',
      rows: [
        row('УК', (f) => f.management_company),
        row('Тип фонда', (f) => fundTypeShort(f.fund_type)),
        row('Класс активов', (f) => title('asset_classes', f.asset_class)),
        row('Специализация', (f) => f.data.classification.specialization || DASH),
        row('Стиль управления', (f) => title('management_styles', f.management_style)),
        row('Ориентир (бенчмарк)', (f) => f.data.classification.benchmark || DASH),
        row('Выплаты дохода', (f) => title('payout_policies', f.payout_policy)),
        row('Для кого', (f) => title('investor_access', f.investor_access)),
      ],
    },
    {
      title: 'Размер',
      rows: [
        row('СЧА', (f) => money(f.nav_mln), { maxOf: (f) => f.nav_mln }),
        row('Место по СЧА', (f) => (f.nav_rank ? String(f.nav_rank) : DASH)),
        row('Дата среза', (f) => formatDate(f.as_of)),
      ],
    },
    {
      title: 'Доходность с учётом выплат, %',
      rows: returnCodes.value.map((c) =>
        row(periodLabel(c), (f) => pct(total(f, periodOf(f, c))), { maxOf: (f) => total(f, periodOf(f, c)) }),
      ),
    },
    {
      title: `За период «${selTitle}»`,
      rows: [
        row('Доходность пая, %', (f) => pct(periodOf(f, sel)?.return_unit_pct), { maxOf: (f) => periodOf(f, sel)?.return_unit_pct }),
        row('Выплаты, % к цене пая', (f) => pct(periodOf(f, sel)?.payouts_pct)),
        row('С учётом выплат, %', (f) => pct(total(f, periodOf(f, sel))), { maxOf: (f) => total(f, periodOf(f, sel)) }),
        row('Приток / отток, млн руб.', (f) => smln(periodOf(f, sel)?.flow_mln), { maxOf: (f) => periodOf(f, sel)?.flow_mln }),
        row('Прибыль фонда, млн руб.', (f) => smln(periodOf(f, sel)?.profit_mln), { maxOf: (f) => periodOf(f, sel)?.profit_mln }),
        row('Место по доходности в классе', (f) => (f.peers.rank_return ? `${f.peers.rank_return} из ${f.peers.count_return}` : DASH)),
      ],
    },
    {
      title: 'Расходы, % в год',
      rows: [
        row('Вознаграждение УК', (f) => pct(f.management_fee_pct), { minOf: (f) => f.management_fee_pct }),
        row('Инфраструктура', (f) => pct(f.infrastructure_fee_pct), { minOf: (f) => f.infrastructure_fee_pct }),
        row('Прочие расходы', (f) => pct(f.other_fee_pct), { minOf: (f) => f.other_fee_pct }),
        row('TER', (f) => pct(f.ter_pct), { minOf: (f) => f.ter_pct }),
      ],
    },
    {
      title: 'Описание',
      rows: [
        row('Тип стратегии / философия', (f) => f.data.classification.strategy || DASH, { long: true }),
        row('Выплаты (описание)', (f) => f.data.payouts?.description || DASH, { long: true }),
        row('Пробелы в данных', (f) => f.data.quality?.gaps || DASH, { long: true }),
        row('Расхождения', (f) => f.data.quality?.discrepancies || DASH, { long: true }),
      ],
    },
  ]
})

const visibleGroups = computed(() =>
  groups.value
    .map((g) => ({ ...g, rows: onlyDiff.value ? g.rows.filter((r) => r.diff) : g.rows }))
    .filter((g) => g.rows.length),
)

// ---------------- quarterly returns, one line per fund (color = position in the comparison)
const quarterCodes = computed(() => {
  const codes = new Set<string>()
  for (const f of items.value) for (const p of f.periods) if (p.kind === 'quarter') codes.add(p.code)
  return [...codes].sort()
})

const quarterOption = computed(() => ({
  textStyle,
  tooltip: { ...tooltipBase, trigger: 'axis', valueFormatter: (v: number | null) => (v == null ? DASH : pct(v)) },
  legend: { ...legendBase, type: 'scroll', data: items.value.map((f) => f.name) },
  grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
  xAxis: categoryAxis(quarterCodes.value.map(periodName), { boundaryGap: false, axisLabel: quarterAxisLabel }),
  yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
  series: items.value.map((f, i) => ({
    name: f.name,
    type: 'line',
    symbol: 'circle',
    symbolSize: 8,
    lineStyle: { width: 2, color: SERIES[i] },
    itemStyle: { color: SERIES[i], borderColor: '#fff', borderWidth: 2 },
    data: quarterCodes.value.map((c) => total(f, periodOf(f, c))),
  })),
}))

const quarterTable = computed(() => ({
  columns: ['Квартал', ...items.value.map((f) => f.name)],
  rows: quarterCodes.value.map((c) => [periodName(c), ...items.value.map((f) => fixed(total(f, periodOf(f, c)), 2))]),
}))

</script>

<style scoped>
.page-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.spacer {
  flex: 1;
}
.chart {
  margin-bottom: 12px;
}
.wrap {
  overflow-x: auto;
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}
.cmp {
  border-collapse: collapse;
  width: 100%;
  font-size: 13px;
}
.cmp th,
.cmp td {
  border-bottom: 1px solid #eef0f3;
  padding: 7px 10px;
  text-align: left;
  vertical-align: top;
  min-width: 200px;
}
.cmp th {
  position: sticky;
  top: 0;
  background: #fafbfc;
  font-weight: 600;
}
.attr {
  min-width: 210px !important;
  width: 210px;
  color: #666;
  background: #fafbfc;
  position: sticky;
  left: 0;
}
.group td {
  background: #f1f5fa;
  color: #1f4e79;
  font-weight: 600;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.diff td:not(.attr) {
  background: #fffbea;
}
.long {
  white-space: pre-line;
  font-size: 12px;
  line-height: 1.4;
}
.best {
  font-weight: 700;
}
.ph {
  display: flex;
  align-items: flex-start;
  gap: 6px;
}
.ph-text {
  flex: 1;
}
.ph a {
  color: var(--el-color-primary);
  text-decoration: none;
}
.dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex: none;
  margin-top: 5px;
}
.note {
  font-size: 12px;
  color: #777;
}
</style>
