<template>
  <div v-loading="loading" class="api-page">
    <el-card shadow="never" class="block">
      <h3>Как подключиться</h3>
      <ol class="steps">
        <li>Выпустите <router-link :to="{ path: '/data/tokens', query: { domain: api.domain } }">токен доступа</router-link> для выбранного направления. Для изменения данных нужны права записи в этом разделе и токен «Чтение и загрузка».</li>
        <li>Передавайте его в заголовке <span class="mono">Authorization: Bearer spm_pat_…</span>. Токен действует от вашего имени; все действия попадают в журнал с пометкой «api-token».</li>
        <li>
          Полное описание методов — в OpenAPI:
          <a :href="api.base + '/docs'" target="_blank" rel="noopener">{{ api.base }}/docs</a> ·
          <a href="/api/admin/docs" target="_blank" rel="noopener">администрирование (/api/admin/docs)</a>.
        </li>
      </ol>
    </el-card>

    <el-card shadow="never" class="block">
      <h3>Примеры</h3>
      <el-tabs v-model="lang">
        <el-tab-pane label="curl" name="curl">
          <h4>{{ funds ? 'Облигационные фонды с выплатами за 12 месяцев' : 'Действующие купонные продукты на акции Сбербанка' }}</h4>
          <pre class="json">{{ curlRead }}</pre>
          <h4>Загрузить карточки из файла и дождаться результата (до 30 с)</h4>
          <pre class="json">{{ curlUpload }}</pre>
          <h4>Проверить файл без записи</h4>
          <pre class="json">{{ curlPreview }}</pre>
        </el-tab-pane>
        <el-tab-pane label="Python" name="python">
          <pre class="json">{{ python }}</pre>
        </el-tab-pane>
      </el-tabs>
      <h4>Основные методы</h4>
      <el-table :data="endpoints" size="small" border>
        <el-table-column prop="method" label="Метод" width="80"><template #default="{ row }"><b class="mono">{{ row.method }}</b></template></el-table-column>
        <el-table-column prop="path" label="Путь" width="330"><template #default="{ row }"><span class="mono">{{ row.path }}</span></template></el-table-column>
        <el-table-column prop="what" label="Что делает" />
        <el-table-column prop="role" label="Роль" width="110" />
      </el-table>
    </el-card>

    <el-card v-if="info" shadow="never" class="block">
      <div class="row-between">
        <h3>Формат загрузки {{ info.format }}</h3>
        <el-button size="small" @click="downloadExample"><el-icon><Download /></el-icon>&nbsp;Пример JSON</el-button>
      </div>
      <ul class="rules">
        <li v-for="(r, i) in info.rules" :key="i">{{ r }}</li>
      </ul>
      <h4>Поля карточки</h4>
      <el-table :data="fields" size="small" border row-key="path" default-expand-all max-height="640">
        <el-table-column label="Поле" width="290"><template #default="{ row }"><span class="mono">{{ row.path }}</span><span v-if="row.required" class="req"> *</span></template></el-table-column>
        <el-table-column prop="type" label="Тип" width="150"><template #default="{ row }"><span class="mono muted">{{ row.type }}</span></template></el-table-column>
        <el-table-column prop="description" label="Описание" />
      </el-table>
      <el-collapse class="mt">
        <el-collapse-item title="Пример файла" name="example"><pre class="json">{{ JSON.stringify(info.example, null, 2) }}</pre></el-collapse-item>
        <el-collapse-item v-if="info.payout_example" title="Пример выплаты" name="payout"><pre class="json">{{ JSON.stringify(info.payout_example, null, 2) }}</pre></el-collapse-item>
        <el-collapse-item title="JSON Schema карточки" name="schema"><pre class="json">{{ JSON.stringify(schema, null, 2) }}</pre></el-collapse-item>
      </el-collapse>
      <h4>Коды классификаторов</h4>
      <div class="dicts">
        <div v-for="d in dicts" :key="d.title">
          <b>{{ d.title }}</b> <span class="mono muted">{{ d.field }}</span>
          <el-table :data="d.items" size="small" border class="mt-s">
            <el-table-column label="Код" width="190"><template #default="{ row }"><span class="mono">{{ row.code }}</span></template></el-table-column>
            <el-table-column prop="title" label="Значение" />
          </el-table>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { getPlatform } from '@spm/platform'

import { useData, type FormatInfo } from '../api'

const api = useData()
const funds = api.domain === 'funds'
const info = ref<FormatInfo | null>(null)
const reference = ref<any>(null)
const loading = ref(false)
const lang = ref('curl')
const origin = window.location.origin

onMounted(async () => {
  loading.value = true
  try {
    ;[info.value, reference.value] = await Promise.all([api.format(), getPlatform().http.get(api.base + '/reference')])
  } finally {
    loading.value = false
  }
})

const curlRead = funds ? `curl -s -H "Authorization: Bearer $SPM_TOKEN" \\
  "${origin}/api/funds/funds?asset_class=bonds&has_payouts=true&period=12M&sort=return_total_pct&order=desc&limit=100"` : `curl -s -H "Authorization: Bearer $SPM_TOKEN" \\
  "${origin}/api/catalog/products?active=true&product_type=coupon_autocall&underlying=SBER&limit=100"`
const curlUpload = `curl -s -X POST -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \\
  --data-binary @${api.config.collection}.json \\
  "${origin}${api.base}/imports?wait=30&filename=${api.config.collection}.json"`
const curlPreview = `curl -s -X POST -H "Authorization: Bearer $SPM_TOKEN" -H "Content-Type: application/json" \\
  --data-binary @${api.config.collection}.json "${origin}${api.base}/imports/preview"`
const python = funds ? `import json, os, requests

BASE = "${origin}/api/funds"
S = requests.Session()
S.headers["Authorization"] = f"Bearer {os.environ['SPM_TOKEN']}"

# 1. выгрузить все фонды с показателями за 12 месяцев (постранично)
items, offset = [], 0
while True:
    page = S.get(f"{BASE}/funds", params={"period": "12M", "limit": 500, "offset": offset}).json()
    items += page["items"]
    offset += 500
    if offset >= page["total"]:
        break
print(len(items), "фондов")

# 2. полная карточка (все периоды и выплаты в формате pfm.funds.v1)
card = S.get(f"{BASE}/funds/{items[0]['id']}").json()["data"]

# 3. добавить новый квартал, не трогая остального (mode = merge)
payload = {"format": "pfm.funds.v1", "source": "скрипт", "mode": "merge",
           "funds": [{"key": card["key"], "name": card["name"], "management_company": card["management_company"],
                      "fund_type": card["fund_type"], "classification": card["classification"],
                      "periods": {"2026-Q4": {"flow_mln": 1234.5, "return_unit_pct": 2.1}}}]}  # цифры – для примера
res = S.post(f"{BASE}/imports", params={"wait": 30}, json=payload).json()
print(res["status"], "новых:", res["created"], "изменено:", res["updated"], "ошибок:", res["errors"])

# 4. обзор рынка за 2025 год по облигационным фондам
dash = S.get(f"{BASE}/dashboard", params={"period": "2025", "asset_class": "bonds"}).json()
print(dash["kpi"]["flow_mln"], dash["kpi"]["avg_return_total_pct"])` : `import json, os, requests

BASE = "${origin}/api/catalog"
S = requests.Session()
S.headers["Authorization"] = f"Bearer {os.environ['SPM_TOKEN']}"

# 1. выгрузить действующие выпуски (постранично)
items, offset = [], 0
while True:
    page = S.get(f"{BASE}/products", params={"active": "true", "limit": 500, "offset": offset}).json()
    items += page["items"]
    offset += 500
    if offset >= page["total"]:
        break
print(len(items), "выпусков")

# 2. полная карточка (все условия в формате spm.products.v1)
card = S.get(f"{BASE}/products/{items[0]['id']}").json()["data"]

# 3. загрузить новые выпуски и дождаться результата
payload = {"format": "spm.products.v1", "source": "парсер сайта", "mode": "upsert",
           "products": json.load(open("products.json", encoding="utf-8"))["products"]}
res = S.post(f"{BASE}/imports", params={"wait": 30}, json=payload).json()
print(res["status"], "новых:", res["created"], "изменено:", res["updated"], "ошибок:", res["errors"])

# 4. записать свою оценку (маржу) выпуска
S.post(f"{BASE}/products/{items[0]['id']}/valuations",
       json={"fair_value_pct": 96.2, "model": "Монте-Карло", "inputs": {"vol": 28}})`

const endpoints = funds ? [
  { method: 'GET', path: '/api/funds/funds', what: 'Список фондов с показателями за период (period: 12M, 2025, 2026-Q3 …); фильтры как в каталоге', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/funds/{id}', what: 'Карточка: все периоды, выплаты, документы, место среди фондов класса, похожие фонды', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/funds/export.xlsx', what: 'Выгрузка в Excel «Монитор ОПИФ» с теми же фильтрами (periods – какие периоды)', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/dashboard', what: 'Обзор рынка: СЧА, притоки, доходность, прибыль, TER – за период и по кварталам', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/companies', what: 'Управляющие компании: фонды, СЧА, притоки, доходность', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/periods', what: 'Периоды, за которые есть показатели', role: 'Просмотр' },
  { method: 'GET', path: '/api/funds/reference', what: 'Справочники, коды классификаторов и методика', role: 'Просмотр' },
  { method: 'POST', path: '/api/funds/imports/preview', what: 'Проверка файла без записи: что создастся, что изменится, ошибки', role: 'Оператор' },
  { method: 'POST', path: '/api/funds/imports?wait=30', what: 'Загрузка карточек (фоновая задача); wait – подождать результат', role: 'Оператор' },
  { method: 'POST', path: '/api/funds/imports/convert-excel', what: 'Преобразовать мониторинг ОПИФ или БПИФ из Excel в JSON (без записи)', role: 'Оператор' },
  { method: 'GET', path: '/api/funds/imports/{id}', what: 'Статус и результат загрузки по каждой карточке', role: 'Просмотр' },
  { method: 'POST', path: '/api/funds/funds/{id}/documents', what: 'Прикрепить документ (multipart: file, kind, title, source_url)', role: 'Оператор' },
] : [
  { method: 'GET', path: '/api/catalog/products', what: 'Список выпусков; фильтры как в каталоге (issuer_group, product_type, underlying, active, yield_min …)', role: 'Просмотр' },
  { method: 'GET', path: '/api/catalog/products/{id}', what: 'Карточка: условия, документы, оценки, похожие выпуски', role: 'Просмотр' },
  { method: 'GET', path: '/api/catalog/products/export.xlsx', what: 'Выгрузка в Excel с теми же фильтрами', role: 'Просмотр' },
  { method: 'GET', path: '/api/catalog/dashboard', what: 'Агрегаты сводки (виды, доходности, тренды, базовые активы)', role: 'Просмотр' },
  { method: 'GET', path: '/api/catalog/reference', what: 'Справочники и коды классификаторов', role: 'Просмотр' },
  { method: 'POST', path: '/api/catalog/imports/preview', what: 'Проверка файла без записи: что создастся, что изменится, ошибки', role: 'Оператор' },
  { method: 'POST', path: '/api/catalog/imports?wait=30', what: 'Загрузка выпусков (фоновая задача); wait — подождать результат', role: 'Оператор' },
  { method: 'GET', path: '/api/catalog/imports/{id}', what: 'Статус и результат загрузки по каждой карточке', role: 'Просмотр' },
  { method: 'POST', path: '/api/catalog/products/{id}/valuations', what: 'Добавить оценку стоимости (маржа эмитента)', role: 'Оператор' },
  { method: 'POST', path: '/api/catalog/products/{id}/documents', what: 'Прикрепить документ (multipart: file, kind, title, source_url)', role: 'Оператор' },
]

// ---- field table from the JSON Schema
interface FieldRow {
  path: string
  type: string
  description: string
  required: boolean
  children?: FieldRow[]
}

function resolveRef(schema: any, root: any): any {
  if (schema?.$ref) return root.$defs?.[schema.$ref.split('/').pop()] ?? schema
  if (schema?.anyOf) {
    const nonNull = schema.anyOf.filter((s: any) => s.type !== 'null')
    if (nonNull.length === 1) return { ...resolveRef(nonNull[0], root), description: schema.description ?? nonNull[0].description }
  }
  return schema
}

function typeOf(s: any): string {
  if (s.type === 'array') return `[${s.items?.$ref ? 'объект' : s.items?.type ?? ''}]`
  if (s.properties) return 'объект'
  if (s.format === 'date') return 'дата'
  return { string: 'строка', number: 'число', integer: 'целое', boolean: 'да/нет' }[s.type as string] ?? s.type ?? ''
}

function walk(schema: any, root: any, prefix = ''): FieldRow[] {
  const req = new Set<string>(schema.required ?? [])
  return Object.entries(schema.properties ?? {}).map(([name, raw]) => {
    const s = resolveRef(raw, root)
    const items = s.type === 'array' && s.items?.$ref ? resolveRef(s.items, root) : null
    const row: FieldRow = {
      path: prefix + name + (items ? '[]' : ''),
      type: typeOf(s),
      description: (raw as any).description ?? s.description ?? '',
      required: req.has(name),
    }
    const values = resolveRef(s.additionalProperties, root)
    const nested = s.properties ? s : (items || values)
    if (nested?.properties) row.children = walk(nested, root, row.path + '.')
    return row
  })
}

const schema = computed(() => info.value?.product_schema ?? info.value?.fund_schema)
const fields = computed(() => (schema.value ? walk(schema.value, schema.value) : []))

const dicts = computed(() => {
  const r = reference.value
  if (!r) return []
  return funds ? [
    { title: 'Тип фонда', field: 'fund_type', items: r.fund_types },
    { title: 'Класс активов', field: 'classification.asset_class', items: r.asset_classes },
    { title: 'Стиль управления', field: 'classification.management_style', items: r.management_styles },
    { title: 'Выплаты дохода', field: 'payouts.policy', items: r.payout_policies },
    { title: 'Статус фонда', field: 'status', items: r.statuses },
    { title: 'Для кого', field: 'investor_access', items: r.investor_access },
    { title: 'Ссылка на УК', field: 'quality.uk_link_status', items: r.uk_link_statuses },
    { title: 'Вид ссылки', field: 'links[].kind', items: r.link_kinds },
  ] : [
    { title: 'Вид продукта', field: 'classification.product_type', items: r.product_types.map((t: any) => ({ code: t.code, title: t.title })) },
    { title: 'Класс базового актива', field: 'underlying.asset_class', items: r.asset_classes },
    { title: 'Статус', field: 'status', items: r.statuses },
    { title: 'Защита капитала', field: 'protection.type', items: r.protection_types },
    { title: 'Доступность', field: 'investor_access', items: r.investor_access },
    { title: 'Юридическая форма', field: 'legal_form', items: r.legal_forms },
    { title: 'Вид базового актива', field: 'underlying.items[].kind', items: r.underlying_kinds },
    { title: 'Вид ссылки', field: 'links[].kind', items: r.link_kinds },
  ]
})

function downloadExample() {
  const blob = new Blob([JSON.stringify(info.value!.example, null, 2)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = api.config.format + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
</script>

<style scoped>
.block {
  margin-bottom: 16px;
}
h3 {
  margin: 0 0 10px;
}
h4 {
  margin: 16px 0 6px;
  font-size: 13px;
}
.steps li,
.rules li {
  margin-bottom: 6px;
  font-size: 13px;
  line-height: 1.45;
}
.row-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.req {
  color: #c62828;
}
.mt {
  margin-top: 16px;
}
.mt-s {
  margin-top: 6px;
}
.dicts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 16px;
}
</style>
