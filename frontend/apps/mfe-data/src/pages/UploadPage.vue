<template>
  <div class="upload-page">
    <el-steps :active="step" finish-status="success" simple class="steps">
      <el-step title="Файл" />
      <el-step title="Проверка" />
      <el-step title="Загрузка" />
    </el-steps>

    <!-- step 0: file -->
    <el-card v-if="step === 0" shadow="never">
      <el-upload drag :auto-upload="false" :show-file-list="false" accept=".json,.xlsx" :on-change="onFile" class="drop">
        <el-icon class="drop-icon"><UploadFilled /></el-icon>
        <div class="el-upload__text">Перетащите файл сюда или <em>выберите</em></div>
        <template #tip>
          <div class="tip">
            <b>JSON</b> в формате <span class="mono">{{ api.config.format }}</span> (см. «Формат и API») или
            <b>Excel</b> «{{ api.config.workbook }}» — он будет преобразован в JSON автоматически.
          </div>
        </template>
      </el-upload>
      <el-collapse class="paste">
        <el-collapse-item title="…или вставить JSON текстом" name="paste">
          <el-input v-model="pasted" type="textarea" :rows="10" :placeholder="placeholder" class="mono" />
          <el-button class="mt" :disabled="!pasted.trim()" @click="usePasted">Проверить вставленный JSON</el-button>
        </el-collapse-item>
      </el-collapse>
      <el-alert v-if="fileError" type="error" :title="fileError" show-icon :closable="false" class="mt" />
    </el-card>

    <!-- step 1: preview -->
    <template v-if="step === 1 && envelope">
      <el-card shadow="never" class="block">
        <div class="file-line">
          <el-icon><Document /></el-icon>
          <b>{{ filename || 'вставленный JSON' }}</b>
          <span class="muted">· карточек: {{ ('funds' in envelope ? envelope.funds : envelope.products).length }}</span>
          <div class="spacer" />
          <el-button text @click="reset">Выбрать другой файл</el-button>
        </div>
        <el-form inline size="small" class="opts">
          <el-form-item label="Режим">
            <el-radio-group v-model="mode" :disabled="submitting" @change="runPreview">
              <el-radio-button value="upsert">Заменить карточки целиком</el-radio-button>
              <el-radio-button value="merge">Обновить только переданные поля</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="Источник">
            <el-input v-model="source" placeholder="напр. «Мониторинг 01.12.2026»" style="width: 300px" />
          </el-form-item>
          <el-form-item label="Дата среза">
            <el-date-picker v-model="asOf" value-format="YYYY-MM-DD" format="DD.MM.YYYY" placeholder="не указана" />
          </el-form-item>
        </el-form>
        <el-alert v-if="warnings.length" type="warning" :closable="false" show-icon class="mt">
          <template #title>При преобразовании Excel: замечаний — {{ warnings.length }}</template>
          <ul class="warn-list">
            <li v-for="(w, i) in warnings.slice(0, 20)" :key="i">{{ w }}</li>
          </ul>
        </el-alert>
      </el-card>

      <div v-loading="previewing" class="block">
        <template v-if="preview">
          <div class="summary">
            <div class="s new"><div class="sv">{{ preview.created }}</div><div>новых</div></div>
            <div class="s upd"><div class="sv">{{ preview.updated }}</div><div>изменится</div></div>
            <div class="s same"><div class="sv">{{ preview.unchanged }}</div><div>без изменений</div></div>
            <div class="s err"><div class="sv">{{ preview.errors }}</div><div>с ошибками</div></div>
          </div>
          <el-alert
            v-if="preview.errors"
            type="warning"
            :closable="false"
            show-icon
            class="mt"
            :title="`Карточки с ошибками (${preview.errors}) не будут записаны; остальные загрузятся. Исправьте файл или загрузите как есть.`"
          />
          <el-card shadow="never" class="mt">
            <ItemsTable :key="previewKey" :items="preview.items" />
          </el-card>
          <el-alert v-if="losses.length" class="mt" type="warning" :closable="false" show-icon
            :title="'При замене будут удалены периоды. Затронуто карточек — ' + losses.length + '. Чтобы сохранить историю, обновите только переданные поля.'">
            <div class="losses">
              <div v-for="row in losses" :key="row.index">{{ row.name }} · {{ row.removed_periods?.join(', ') }}</div>
            </div>
            <el-checkbox v-model="confirmed">Подтверждаю удаление этих периодов</el-checkbox>
          </el-alert>
          <div class="actions">
            <el-button @click="reset">Отмена</el-button>
            <el-button type="primary" :disabled="previewing || !(preview.created + preview.updated) || (losses.length > 0 && !confirmed)" :loading="submitting" @click="submit">
              Загрузить: новых {{ preview.created }}, изменений {{ preview.updated }}
            </el-button>
          </div>
        </template>
        <el-alert v-if="previewError" type="error" :title="previewError" show-icon :closable="false" />
      </div>
    </template>

    <!-- step 2: result -->
    <el-card v-if="step === 2 && result" shadow="never">
      <el-result
        :icon="result.status === 'succeeded' ? 'success' : result.status === 'partial' ? 'warning' : result.status === 'failed' ? 'error' : 'info'"
        :title="resultTitle"
      >
        <template #sub-title>
          <div v-if="result.status === 'queued' || result.status === 'running'">
            Загрузка обрабатывается фоновой задачей — результат появится в истории загрузок.
          </div>
          <div v-else>
            Новых: <b>{{ result.created }}</b> · обновлено: <b>{{ result.updated }}</b> · без изменений: {{ result.unchanged }} · с ошибками: {{ result.errors }}
          </div>
        </template>
        <template #extra>
          <el-button type="primary" @click="$router.push(api.path + '/imports/' + result.id)">Подробности загрузки</el-button>
          <el-button @click="$router.push(api.listPath + '?sort=updated_at&order=desc')">Открыть каталог</el-button>
          <el-button @click="reset">Загрузить ещё</el-button>
        </template>
      </el-result>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ElMessage, type UploadFile } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { DOMAINS, getPlatform } from '@spm/platform'
import { normalize, sendTransfer, takeTransfer, type Envelope } from '../upload'

import { useData, type ImportInfo, type Preview } from '../api'
import ItemsTable from '../components/ItemsTable.vue'

const api = useData()
const router = useRouter()
const placeholder = JSON.stringify({ format: api.config.format, [api.config.collection]: [] })
const MAX_MB = 30
const confirmed = ref(false)
let generation = 0
const losses = computed(() => preview.value?.items.filter((row) => row.removed_periods?.length) ?? [])
onMounted(() => {
  const file = takeTransfer(api.domain)
  if (file) accept(file.envelope, file.name)
})

const step = ref(0)
const envelope = ref<Envelope | null>(null)
const filename = ref<string | null>(null)
const warnings = ref<string[]>([])
const fileError = ref('')
const pasted = ref('')
const mode = ref<'upsert' | 'merge'>('upsert')
const source = ref('')
const asOf = ref<string | null>(null)
const preview = ref<Preview | null>(null)
const previewKey = ref(0)
const previewing = ref(false)
const previewError = ref('')
const submitting = ref(false)
const result = ref<ImportInfo | null>(null)

const resultTitle = computed(() => {
  const s = result.value?.status
  return s === 'succeeded' ? 'Загрузка выполнена' : s === 'partial' ? 'Загружено частично' : s === 'failed' ? 'Загрузка не удалась' : 'Загрузка принята'
})

async function acceptJson(raw: unknown, name: string | null) {
  const { domain, envelope } = normalize(raw, api.domain)
  if (domain === api.domain) return accept(envelope, name)
  if (!getPlatform().canWrite(domain)) throw new Error('Нет прав на загрузку в раздел «' + DOMAINS[domain].title + '»')
  sendTransfer({ domain, envelope, name })
  if (await router.replace('/data/' + domain + '/upload')) sendTransfer(null)
}

async function accept(env: Envelope, name: string | null, warns: string[] = []) {
  envelope.value = env
  filename.value = name
  warnings.value = warns
  mode.value = env.mode ?? (api.domain === 'funds' ? 'merge' : 'upsert')
  source.value = env.source ?? ''
  asOf.value = env.as_of ?? null
  step.value = 1
  await runPreview()
}

async function onFile(file: UploadFile) {
  fileError.value = ''
  const raw = file.raw
  if (!raw) return
  if (raw.size > MAX_MB * 1024 * 1024) {
    fileError.value = `Файл больше ${MAX_MB} МБ — разбейте его на части или загрузите через API`
    return
  }
  try {
    if (raw.name.toLowerCase().endsWith('.xlsx')) {
      const res = await api.convertExcel(raw)
      await accept(api.domain === 'funds' ? { ...res.envelope, mode: 'merge' } : res.envelope, raw.name, res.warnings)
    } else {
      const text = await raw.text()
      let parsed: unknown
      try {
        parsed = JSON.parse(text)
      } catch (e: any) {
        throw new Error(`Файл не является корректным JSON: ${e.message}`)
      }
      await acceptJson(parsed, raw.name)
    }
  } catch (e: any) {
    fileError.value = e.message
  }
}

async function usePasted() {
  fileError.value = ''
  try {
    await acceptJson(JSON.parse(pasted.value), null)
  } catch (e: any) {
    fileError.value = e.message
  }
}

function body(): Envelope {
  return { ...envelope.value!, mode: mode.value, source: source.value || null, as_of: asOf.value || null }
}

async function runPreview() {
  const request = ++generation
  confirmed.value = false
  previewing.value = true
  previewError.value = ''
  preview.value = null
  try {
    const result = await api.preview(body())
    if (request !== generation) return
    preview.value = result
    previewKey.value++
  } catch (e: any) {
    if (request === generation) previewError.value = e.message
  } finally {
    if (request === generation) previewing.value = false
  }
}

async function submit() {
  if (submitting.value || !preview.value || previewing.value || (losses.value.length && !confirmed.value)) return
  submitting.value = true
  try {
    result.value = await api.create(body(), filename.value, 30)
    step.value = 2
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    submitting.value = false
  }
}

function reset() {
  if (submitting.value) return
  generation++
  step.value = 0
  envelope.value = null
  preview.value = null
  result.value = null
  warnings.value = []
  fileError.value = ''
  previewError.value = ''
}
</script>

<style scoped>
.steps {
  margin-bottom: 16px;
}
.drop :deep(.el-upload-dragger) {
  padding: 48px 20px;
}
.drop-icon {
  font-size: 56px;
  color: #9dc8f7;
}
.tip {
  margin-top: 10px;
  font-size: 13px;
  color: #555;
}
.paste {
  margin-top: 16px;
}
.mt {
  margin-top: 12px;
}
.block {
  margin-bottom: 16px;
}
.file-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.spacer {
  flex: 1;
}
.opts {
  margin-top: 12px;
}
.losses {
  max-height: 170px;
  overflow: auto;
}
.warn-list {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 12px;
}
.summary {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}
.s {
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-left-width: 4px;
  border-radius: 8px;
  padding: 10px 16px;
  font-size: 13px;
  color: #555;
}
.sv {
  font-size: 26px;
  font-weight: 600;
  color: #191919;
}
.s.new {
  border-left-color: #0aac23;
}
.s.upd {
  border-left-color: #257de0;
}
.s.same {
  border-left-color: #c2c2c2;
}
.s.err {
  border-left-color: #dc3c3d;
}
.actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 16px;
}
</style>
