<template>
  <div v-loading="loading">
    <div class="page-toolbar">
      <span class="muted">Выпусков в сравнении: {{ products.length }} (до {{ COMPARE_MAX }}). Добавляйте их галочкой в каталоге или кнопкой в карточке.</span>
      <div class="spacer" />
      <el-switch v-model="onlyDiff" active-text="Только различия" />
      <el-button :disabled="!products.length" @click="clear">Очистить</el-button>
    </div>
    <el-empty v-if="!loading && !products.length" description="Нет выпусков для сравнения">
      <el-button type="primary" @click="$router.push('/market/products')">Перейти в каталог</el-button>
    </el-empty>
    <div v-else class="wrap">
      <table class="cmp">
        <thead>
          <tr>
            <th class="attr" />
            <th v-for="p in products" :key="p.id">
              <div class="ph">
                <span class="dot" :style="{ background: issuerColor(p.issuer_group) }" />
                <router-link :to="`/market/products/${p.id}`">{{ p.issuer_group }} {{ p.name || p.series }}</router-link>
                <el-button text size="small" @click="remove(p.id)"><el-icon><Close /></el-icon></el-button>
              </div>
            </th>
          </tr>
        </thead>
        <tbody>
          <template v-for="g in visibleGroups" :key="g.title">
            <tr class="group"><td :colspan="products.length + 1">{{ g.title }}</td></tr>
            <tr v-for="r in g.rows" :key="r.label" :class="{ diff: r.diff }">
              <td class="attr">{{ r.label }}</td>
              <td v-for="(v, i) in r.values" :key="i" :class="{ long: r.long, best: r.best === i }">{{ v }}</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { api, type ProductDetail } from '../api'
import { issuerColor } from '../charts'
import { compare, COMPARE_MAX } from '../compare'
import { formatDate, money, pct, years } from '../format'
import { TERM_LABELS } from '../labels'
import { loadReference, protectionLabel, title, typeTitle } from '../ref'

const products = ref<ProductDetail[]>([])
const loading = ref(false)
const onlyDiff = ref(false)

async function load() {
  loading.value = true
  try {
    await loadReference()
    const res = await Promise.allSettled(compare.ids.map((id) => api.product(id)))
    products.value = res.filter((r): r is PromiseFulfilledResult<ProductDetail> => r.status === 'fulfilled').map((r) => r.value)
    // drop ids that no longer exist
    compare.ids.splice(0, compare.ids.length, ...products.value.map((p) => p.id))
  } finally {
    loading.value = false
  }
}
onMounted(load)

function remove(id: string) {
  compare.ids.splice(compare.ids.indexOf(id), 1)
  products.value = products.value.filter((p) => p.id !== id)
}
function clear() {
  compare.ids.splice(0)
  products.value = []
}

interface Row {
  label: string
  values: string[]
  diff: boolean
  long?: boolean
  best?: number
}

function row(label: string, get: (p: ProductDetail) => string, opts: { long?: boolean; maxOf?: (p: ProductDetail) => number | null | undefined } = {}): Row {
  const values = products.value.map(get)
  let best: number | undefined
  if (opts.maxOf && products.value.length > 1) {
    const nums = products.value.map((p) => opts.maxOf!(p) ?? null)
    const max = Math.max(...nums.filter((x): x is number => x !== null))
    if (Number.isFinite(max)) best = nums.indexOf(max)
  }
  return { label, values, diff: new Set(values).size > 1, long: opts.long, best }
}

const groups = computed(() => {
  const ps = products.value
  const termKeys = [...new Set(ps.flatMap((p) => Object.keys(p.data.terms ?? {})))]
  return [
    {
      title: 'Выпуск',
      rows: [
        row('Эмитент', (p) => p.issuer || p.issuer_group),
        row('Серия', (p) => p.series),
        row('ISIN', (p) => p.isin || '—'),
        row('Статус', (p) => title('statuses', p.status)),
        row('Доступность', (p) => title('investor_access', p.investor_access)),
        row('Юр. форма', (p) => title('legal_forms', p.legal_form)),
      ],
    },
    {
      title: 'Конструкция',
      rows: [
        row('Вид продукта', (p) => typeTitle(p.product_type)),
        row('Подвид', (p) => p.subtype || '—'),
        row('Класс базового актива', (p) => title('asset_classes', p.asset_class)),
        row('Базовые активы', (p) => p.underlying_codes.join(', ') || '—'),
        row('Защита капитала', (p) => protectionLabel(p.protection_type, p.protection_level)),
        row('Автоколл', (p) => (p.autocall === true ? 'есть' : p.autocall === false ? 'нет' : '—')),
        row('Периодичность выплат', (p) => p.data.income?.coupon_frequency || '—'),
        ...termKeys.map((k) => row(TERM_LABELS[k] ?? k, (p) => String(p.data.terms?.[k] ?? '—'))),
      ],
    },
    {
      title: 'Доходность и цена',
      rows: [
        row('Ориентир дохода, % год.', (p) => pct(p.target_yield_pa), { maxOf: (p) => p.target_yield_pa }),
        row('Умеренный сценарий', (p) => pct(p.moderate_pa), { maxOf: (p) => p.moderate_pa }),
        row('Умеренный, сложный %', (p) => pct(p.moderate_compound_pa), { maxOf: (p) => p.moderate_compound_pa }),
        row('Позитивный сценарий', (p) => pct(p.data.scenarios?.positive_pa)),
        row('Негативный сценарий', (p) => pct(p.data.scenarios?.negative_pa)),
        row('Цена размещения', (p) => pct(p.issue_price_pct)),
        row('Наша маржа, % год.', (p) => pct(p.valuations[0]?.margin_pa)),
        row('Риск-рейтинг', (p) => (p.risk_rating ? `${p.risk_rating} из 7` : '—')),
      ],
    },
    {
      title: 'Сроки и объём',
      rows: [
        row('Срок', (p) => years(p.tenor_years)),
        row('Начало размещения', (p) => formatDate(p.placement_date)),
        row('Погашение', (p) => formatDate(p.maturity_date)),
        row('Валюта', (p) => p.currency || '—'),
        row('Мин. сумма', (p) => p.data.pricing?.min_investment_text || money(p.data.pricing?.min_investment, p.currency)),
        row('Размещено', (p) => money(p.placed_amount, p.currency)),
      ],
    },
    {
      title: 'Описание',
      rows: [
        row('Доход / купон', (p) => p.data.income?.description || '—', { long: true }),
        row('Краткое описание', (p) => p.data.texts?.description || '—', { long: true }),
        row('Ключевые риски', (p) => p.data.texts?.key_risks || '—', { long: true }),
        row('Издержки', (p) => p.data.texts?.costs || '—', { long: true }),
      ],
    },
  ]
})

const visibleGroups = computed(() =>
  groups.value
    .map((g) => ({ ...g, rows: onlyDiff.value ? g.rows.filter((r) => r.diff) : g.rows }))
    .filter((g) => g.rows.length),
)
</script>

<style scoped>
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
  min-width: 190px !important;
  width: 190px;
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
  align-items: center;
  gap: 6px;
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
}
</style>
