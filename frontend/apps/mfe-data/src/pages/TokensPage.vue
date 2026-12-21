<template>
  <div>
    <el-alert type="info" :closable="false" show-icon class="block">
      <template #title>Токены доступа — для скриптов и интеграций</template>
      Токен действует от вашего имени с выбранными правами и показывается <b>один раз</b> при создании — сохраните его в надёжном месте
      (менеджер паролей, хранилище секретов). Не передавайте токен другим людям; если он мог утечь — отзовите его.
      Как пользоваться — на странице <router-link :to="'/data/' + initialDomain + '/api'">«Формат и API»</router-link>.
    </el-alert>

    <div class="page-toolbar">
      <el-button type="primary" @click="openCreate"><el-icon><Plus /></el-icon>&nbsp;Новый токен</el-button>
      <el-checkbox v-model="includeInactive" @change="load">Показать отозванные</el-checkbox>
      <el-checkbox v-if="isAdmin" v-model="allUsers" @change="load">Все пользователи</el-checkbox>
    </div>

    <el-table v-loading="loading" :data="tokens" size="small" border empty-text="Токенов нет">
      <el-table-column prop="name" label="Название" min-width="180" />
      <el-table-column v-if="allUsers" prop="username" label="Пользователь" width="140" />
      <el-table-column label="Токен" width="170"><template #default="{ row }"><span class="mono">{{ row.prefix }}…</span></template></el-table-column>
      <el-table-column label="Направление" width="200">
        <template #default="{ row }">{{ DOMAINS[row.domain as Domain].title }}</template>
      </el-table-column>
      <el-table-column label="Права" width="160">
        <template #default="{ row }"><el-tag size="small" :type="row.scope === 'write' ? 'warning' : 'info'">{{ row.scope === 'write' ? 'чтение и загрузка' : 'чтение' }}</el-tag></template>
      </el-table-column>
      <el-table-column label="Создан" width="150"><template #default="{ row }">{{ formatDateTime(row.created_at) }}</template></el-table-column>
      <el-table-column label="Действует до" width="120"><template #default="{ row }">{{ row.expires_at ? formatDate(row.expires_at) : 'бессрочно' }}</template></el-table-column>
      <el-table-column label="Использован" width="150"><template #default="{ row }">{{ row.last_used_at ? formatDateTime(row.last_used_at) : 'ни разу' }}</template></el-table-column>
      <el-table-column label="Статус" width="110">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === 'active' ? 'success' : row.status === 'expired' ? 'warning' : 'danger'" effect="plain">
            {{ { active: 'действует', expired: 'истёк', revoked: 'отозван' }[row.status as 'active'] }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column width="100">
        <template #default="{ row }">
          <el-button v-if="row.status !== 'revoked'" text type="danger" size="small" @click="revoke(row)">Отозвать</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="createOpen" title="Новый токен доступа" width="520px" :close-on-click-modal="false">
      <el-form :model="form" label-width="140px">
        <el-form-item label="Название" required>
          <el-input v-model="form.name" maxlength="100" placeholder="напр. «Парсер сайтов эмитентов»" />
        </el-form-item>
        <el-form-item label="Направление">
          <el-select v-model="form.domain" @change="form.scope = 'read'">
            <el-option v-for="(entry, id) in DOMAINS" :key="id" :label="entry.title" :value="id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Права">
          <el-radio-group v-model="form.scope">
            <el-radio value="read">Чтение данных</el-radio>
            <el-radio value="write" :disabled="!isOperator">Чтение и изменение данных</el-radio>
          </el-radio-group>
          <div v-if="!isOperator" class="hint">У вас нет прав редактирования в этом направлении.</div>
        </el-form-item>
        <el-form-item label="Срок действия">
          <el-select v-model="form.expires_in_days" style="width: 200px">
            <el-option :value="30" label="30 дней" />
            <el-option :value="90" label="90 дней" />
            <el-option :value="180" label="180 дней" />
            <el-option :value="365" label="1 год" />
            <el-option :value="null" label="бессрочно" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createOpen = false">Отмена</el-button>
        <el-button type="primary" :loading="creating" :disabled="!form.name.trim()" @click="create">Выпустить</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="createdOpen" title="Токен создан" width="620px" :close-on-click-modal="false" @closed="created = ''">
      <el-alert type="warning" :closable="false" show-icon title="Скопируйте токен сейчас — потом его нельзя будет посмотреть." />
      <div class="token-box">
        <span class="mono token">{{ created }}</span>
        <el-button type="primary" @click="copy"><el-icon><CopyDocument /></el-icon>&nbsp;Копировать</el-button>
      </div>
      <template #footer><el-button type="primary" @click="createdOpen = false">Готово, токен сохранён</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute } from 'vue-router'
import { computed, onMounted, reactive, ref } from 'vue'

import { DOMAINS, type Domain, formatDate, formatDateTime, getPlatform, Role } from '@spm/platform'

import { api, type TokenInfo } from '../api'

const platform = getPlatform()
const route = useRoute()
const initialDomain = computed<Domain>(() => route.query.domain === 'funds' ? 'funds' : 'catalog')
const isOperator = computed(() => platform.canWrite(form.domain))
const isAdmin = platform.hasRole(Role.Admin)
const tokens = ref<TokenInfo[]>([])
const loading = ref(false)
const includeInactive = ref(false)
const allUsers = ref(false)
const createOpen = ref(false)
const createdOpen = ref(false)
const creating = ref(false)
const created = ref('')
const form = reactive({ domain: initialDomain.value, name: '', scope: 'read' as 'read' | 'write', expires_in_days: 90 as number | null })

async function load() {
  loading.value = true
  try {
    tokens.value = await api.tokens.list(allUsers.value, includeInactive.value)
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function openCreate() {
  form.domain = initialDomain.value
  form.name = ''
  form.scope = 'read'
  form.expires_in_days = 90
  createOpen.value = true
}

async function create() {
  creating.value = true
  try {
    const res = await api.tokens.create({ domain: form.domain, name: form.name.trim(), scope: form.scope, expires_in_days: form.expires_in_days })
    created.value = res.token
    createOpen.value = false
    createdOpen.value = true
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    creating.value = false
  }
}

async function copy() {
  try {
    await navigator.clipboard.writeText(created.value)
    ElMessage.success('Скопировано')
  } catch {
    ElMessage.warning('Не удалось скопировать автоматически — выделите токен и скопируйте вручную')
  }
}

async function revoke(t: TokenInfo) {
  await ElMessageBox.confirm(`Отозвать токен «${t.name}»? Скрипты, которые им пользуются, перестанут работать.`, 'Отзыв токена', {
    type: 'warning',
    confirmButtonText: 'Отозвать',
  })
  try {
    await api.tokens.revoke(t.id)
    ElMessage.success('Токен отозван')
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}
</script>

<style scoped>
.block {
  margin-bottom: 16px;
}
.hint {
  font-size: 12px;
  color: #888;
}
.token-box {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-top: 16px;
  background: #f7f8fa;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px;
}
.token {
  flex: 1;
  word-break: break-all;
  font-size: 13px;
  user-select: all;
}
</style>
