<template>
  <el-button v-if="domains.some((d) => platform.canWrite(d))" :icon="Brush" @click="open">
    Цвета организаций
  </el-button>
  <el-dialog
    v-model="visible" title="Цвета организаций" width="min(740px, 94vw)" top="6vh" append-to-body
    :close-on-click-modal="false" :close-on-press-escape="!saving" :show-close="!saving" :before-close="beforeClose"
  >
    <div class="scope">Цвета в обзоре рынка и каталоге изменятся у всех пользователей.</div>
    <el-tabs v-model="active" class="domains">
      <el-tab-pane v-for="d in domains" :key="d" :name="d" :disabled="saving">
        <template #label>
          {{ labels[d] }}<span v-if="changes[d].size" class="changed"> · {{ changes[d].size }}</span>
          <el-icon v-if="!platform.canWrite(d)" class="lock" title="Только просмотр"><Lock /></el-icon>
        </template>
      </el-tab-pane>
    </el-tabs>
    <div v-loading="loading[active] || saving" class="body">
      <el-alert v-if="errors[active]" type="error" :closable="false" :title="errors[active]" show-icon>
        <el-button link type="primary" @click="load(active)">Повторить загрузку</el-button>
      </el-alert>
      <template v-else-if="rows[active].length">
        <div v-if="!canEdit" class="readonly">Только просмотр. У вас нет прав на изменение данных этого направления.</div>
        <div class="workspace">
          <div class="directory">
            <el-input v-model="search[active]" :prefix-icon="Search" placeholder="Найти организацию" clearable />
            <div class="organizations" role="group" :aria-label="labels[active]">
              <button
                v-for="row in filtered" :key="row.name" type="button" :aria-pressed="row === selected"
                class="organization" @click="selection[active] = row.name"
              >
                <span class="dot" :style="{ background: effective(row) }" />
                <span class="name">{{ row.name }}</span>
                <span class="mode" :class="{ changed: changes[active].has(row.name) }">
                  {{ row.draft === null ? 'Авто' : 'Вручную' }}
                </span>
              </button>
              <div v-if="!filtered.length" class="scope">Ничего не найдено</div>
            </div>
          </div>
          <div v-if="selected" class="editor">
            <div class="heading">
              <strong class="name">{{ selected.name }}</strong>
              <el-radio-group
                size="small" :model-value="selected.draft === null ? 'auto' : 'manual'" :disabled="!canEdit"
                @change="switchMode"
              >
                <el-radio-button value="auto">Авто</el-radio-button>
                <el-radio-button value="manual">Вручную</el-radio-button>
              </el-radio-group>
            </div>
            <div class="field">
              <el-color-picker
                :key="active + selected.name" :model-value="effective(selected)" color-format="hex"
                :disabled="!canEdit" aria-label="Выбрать оттенок" @change="setColor"
              />
              <el-input
                :model-value="selected.draft ?? effective(selected)" aria-label="Код цвета HEX"
                :disabled="!canEdit" placeholder="#RRGGBB" @input="setColor" @blur="normalizeInput"
              >
                <template #suffix>HEX</template>
              </el-input>
            </div>
            <div v-if="canEdit" class="swatches" role="group" aria-label="Быстрый выбор цвета">
              <button
                v-for="hex in presets" :key="hex" type="button" :aria-label="hex" :title="hex"
                :aria-pressed="effective(selected) === hex" @click="setColor(hex)"
                :style="{ background: hex, color: luminance(hex) > 0.35 ? '#191919' : '#fff' }"
              >
                <el-icon v-if="effective(selected) === hex"><Check /></el-icon>
              </button>
            </div>
            <div v-if="invalid(selected)" role="alert" class="error">Введите шесть символов 0–9 или A–F, например #21A038.</div>
            <div v-else-if="warnings.length" class="warning" aria-live="polite">{{ warnings.join(' ') }}</div>
          </div>
        </div>
        <div v-if="selected" class="preview">
          <div class="heading">
            <strong>{{ active === 'catalog' ? 'Выпуски по эмитентам' : 'Фонды по УК' }}</strong>
            <span class="scope">Предпросмотр · весь каталог</span>
          </div>
          <div v-for="row in preview" :key="row.name" class="bar-row">
            <span class="bar-name" :title="row.name"><span class="dot" :style="{ background: effective(row) }" />{{ row.name }}</span>
            <div><div class="bar" :style="{ background: effective(row), width: row.count / preview[0].count * 100 + '%' }" /></div>
            <span class="count">{{ row.count }}</span>
          </div>
        </div>
      </template>
      <el-empty v-else-if="!loading[active]" :image-size="64" :description="active === 'catalog' ? 'В каталоге пока нет выпусков' : 'В каталоге пока нет фондов'" />
    </div>
    <el-alert v-if="saveError" type="error" :title="saveError" show-icon :closable="false" />
    <template #footer>
      <div class="footer">
        <el-button v-if="badInput" type="danger" link @click="showInvalid">Проверьте цвет · {{ badInput.row.name }}</el-button>
        <span v-else-if="dirty" class="scope">Изменено организаций · {{ dirty }}</span>
        <div class="actions">
          <el-button :disabled="saving" @click="visible = false">{{ dirty ? 'Отменить' : 'Закрыть' }}</el-button>
          <el-button type="primary" :loading="saving" :disabled="!dirty || !!badInput" @click="save">Сохранить</el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { Brush, Check, Lock, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, reactive, ref } from 'vue'

import { getPlatform, type Domain } from '../index'
import { automaticColor, luminance, palettes, parseHex, similar, type Organization } from '../organizationColors'

type Row = Organization & { draft: string | null; manual: string | null }
const props = defineProps<{ domain: Domain }>()
const platform = getPlatform()
const domains: Domain[] = ['catalog', 'funds']
const labels = { catalog: 'Эмитенты', funds: 'Управляющие компании' }
const presets = [
  '#21A038', '#00B894', '#0094AB', '#257DE0', '#1456BC', '#7952C5', '#BF4FAD', '#D74560',
  '#8ABD38', '#F2C025', '#F2A600', '#F47230', '#E54536', '#983646', '#526885', '#26374B',
]
const visible = ref(false)
const active = ref<Domain>(props.domain)
const rows = reactive<Record<Domain, Row[]>>({ catalog: [], funds: [] })
const search = reactive({ catalog: '', funds: '' })
const selection = reactive({ catalog: '', funds: '' })
const loading = reactive({ catalog: false, funds: false })
const errors = reactive({ catalog: '', funds: '' })
const saving = ref(false)
const saveError = ref('')
const canEdit = computed(() => platform.canWrite(active.value) && !saving.value)
const filtered = computed(() => {
  const query = search[active.value].trim().toLowerCase()
  return rows[active.value].filter((r) => r.name.toLowerCase().includes(query))
})
const selected = computed(() => filtered.value.find((r) => r.name === selection[active.value]) ?? filtered.value[0])
const preview = computed(() => {
  const top = rows[active.value].filter((r) => r !== selected.value).sort((a, b) => b.count - a.count).slice(0, 3)
  return [...top, selected.value].sort((a, b) => b.count - a.count)
})

function effective(row: Row) {
  return (row.draft !== null && (parseHex(row.draft) || row.manual)) || automaticColor(active.value, row.name)
}

const warnings = computed(() => {
  const color = effective(selected.value)
  const other = rows[active.value].find((r) => r !== selected.value && similar(color, effective(r)))
  const messages: string[] = []
  if (other) messages.push('Похожий цвет у организации «' + other.name + '».')
  if (luminance(color) > 0.65) messages.push('На белом фоне оттенок будет плохо виден.')
  return messages
})

function setColor(value: string | null) {
  if (!canEdit.value || !selected.value) return
  selected.value.draft = value
  if (value && parseHex(value)) selected.value.manual = parseHex(value)
}

function switchMode(mode: string | number | boolean | undefined) {
  setColor(mode === 'auto' ? null : selected.value.manual ?? effective(selected.value))
}

function normalizeInput() {
  const row = selected.value
  if (row?.draft && parseHex(row.draft)) row.draft = parseHex(row.draft)
}

function invalid(row: Row) {
  return row.draft !== null && !parseHex(row.draft)
}

const badInput = computed(() => {
  for (const domain of domains) {
    const row = rows[domain].find(invalid)
    if (row) return { domain, row }
  }
})

function showInvalid() {
  if (!badInput.value) return
  const { domain, row } = badInput.value
  active.value = domain
  search[domain] = ''
  selection[domain] = row.name
}

function changed(domain: Domain) {
  const edits = new Map<string, string | null>()
  for (const row of rows[domain]) {
    const color = row.draft === null ? null : parseHex(row.draft)
    if (color !== row.color || invalid(row)) edits.set(row.name, color)
  }
  return edits
}
const changes = computed(() => ({ catalog: changed('catalog'), funds: changed('funds') }))
const dirty = computed(() => changes.value.catalog.size + changes.value.funds.size)

function populate(domain: Domain, items: Organization[]) {
  rows[domain] = items.map((item) => ({ ...item, draft: item.color, manual: item.color }))
}

async function load(domain: Domain) {
  loading[domain] = true
  errors[domain] = ''
  try {
    populate(domain, await palettes[domain].load(platform.http))
  } catch (e: any) {
    errors[domain] = e.message
  } finally {
    loading[domain] = false
  }
}

function open() {
  active.value = props.domain
  visible.value = true
  saveError.value = ''
  for (const d of domains) {
    search[d] = selection[d] = ''
    rows[d] = []
    void load(d)
  }
}

function beforeClose(done: () => void) {
  if (saving.value) return
  if (!dirty.value) return done()
  ElMessageBox.confirm('Закрыть окно без сохранения изменений?', 'Цвета организаций', {
    confirmButtonText: 'Закрыть', cancelButtonText: 'Продолжить редактирование',
  }).then(() => done()).catch(() => {})
}

async function save() {
  if (saving.value || badInput.value) return
  saving.value = true
  saveError.value = ''
  const saved: string[] = []
  try {
    for (const d of domains) {
      const edits = changes.value[d]
      if (!edits.size || !platform.canWrite(d)) continue
      try {
        populate(d, await palettes[d].save(platform.http, edits))
        saved.push(labels[d])
      } catch (e: any) {
        active.value = d
        saveError.value = (saved.length ? 'Сохранено: ' + saved.join(', ') + '. ' : '') + labels[d] + ' — ' + e.message
        return
      }
    }
    visible.value = false
    ElMessage.success('Цвета организаций сохранены')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.scope, .mode { font-size: 13px; color: var(--el-text-color-regular); }
.domains { margin-top: 8px; }
.lock { margin-left: 5px; }
.body { min-height: 110px; }
.workspace { display: grid; grid-template-columns: minmax(0, 42%) minmax(0, 1fr); gap: 20px; }
.organizations { display: grid; gap: 4px; margin-top: 8px; max-height: 232px; overflow-y: auto; }
.organization { display: flex; align-items: center; gap: 9px; padding: 10px; border: 1px solid transparent; border-radius: 6px; text-align: left; color: inherit; font: inherit; background: none; cursor: pointer; }
.organization:hover { background: var(--el-fill-color-light); }
.organization[aria-pressed="true"] { background: var(--el-color-primary-light-9); border-color: var(--el-color-primary-light-6); color: var(--el-color-primary-dark-2); font-weight: 600; }
.name { overflow-wrap: anywhere; }
.dot { display: inline-block; flex: none; width: 11px; height: 11px; border-radius: 50%; box-shadow: inset 0 0 0 1px #0002; }
.mode { margin-left: auto; font-weight: 400; font-size: 12px; }
.changed { color: var(--el-color-primary-dark-2); font-weight: 600; }
.editor { display: flex; flex-direction: column; gap: 16px; border-left: 1px solid var(--el-border-color-lighter); padding: 4px 4px 4px 20px; }
.heading, .footer { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.heading strong { font-size: 15px; color: var(--el-text-color-primary); }
.field, .actions { display: flex; gap: 8px; }
.field :deep(input) { font-family: Consolas, monospace; font-size: 15px; }
.swatches { display: grid; grid-template-columns: repeat(8, 1fr); gap: 10px; }
.swatches button { border: 0; padding: 0; border-radius: 5px; aspect-ratio: 1; cursor: pointer; display: grid; place-items: center; font-size: 17px; }
.swatches button[aria-pressed=true] { box-shadow: 0 0 0 2px #fff, 0 0 0 3px var(--el-text-color-regular); }
.readonly, .warning, .error { font-size: 13px; line-height: 1.45; }
.readonly { margin-bottom: 12px; }
.warning { color: #965515; }
.error { color: #b32a32; }
.preview { margin: 18px 0 6px; padding: 15px; border-radius: 8px; border: 1px solid var(--el-border-color-light); }
.bar-row { display: grid; grid-template-columns: 30% minmax(0,1fr) 54px; align-items: center; gap: 10px; font-size: 13px; margin-top: 10px; }
.bar-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-name .dot { margin-right: 7px; }
.bar { height: 14px; min-width: 2px; border-radius: 0 4px 4px 0; }
.count { text-align: right; font-variant-numeric: tabular-nums; }
.actions { margin-left: auto; }
.actions .el-button { margin: 0; }
.footer > .el-button { max-width: 100%; white-space: normal; overflow-wrap: anywhere; }
@media (max-width: 690px) {
  .workspace { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .organizations { max-height: 140px; }
  .editor { border-left: 0; padding: 4px; gap: 12px; }
  .swatches { grid-template-columns: repeat(auto-fit, minmax(34px, 1fr)); }
  .bar-row { grid-template-columns: 40% minmax(0, 1fr) 40px; }
}
</style>
