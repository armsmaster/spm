<template>
  <div v-loading="loading" class="product">
    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" />
    <template v-if="p">
      <div class="head">
        <div class="head-main">
          <el-button text @click="back"><el-icon><ArrowLeft /></el-icon>&nbsp;Назад</el-button>
          <div class="crumbs">
            <span class="dot" :style="{ background: issuerColor(p.issuer_group) }" />
            <b>{{ p.issuer_group }}</b>
            <span class="muted">· {{ p.issuer || '' }}</span>
          </div>
          <h2>{{ p.name || p.series }}</h2>
          <div class="ids mono">
            <span v-if="p.name">{{ p.series }}</span>
            <span v-if="p.isin">ISIN {{ p.isin }}</span>
            <span class="muted">ключ {{ p.key }}</span>
          </div>
          <div class="tags">
            <el-tag :type="STATUS_TAG[p.status]" effect="plain">{{ title('statuses', p.status) }}</el-tag>
            <el-tag effect="plain">{{ typeTitle(p.product_type) }}</el-tag>
            <el-tag :type="PROTECTION_TAG[p.protection_type]">{{ protectionLabel(p.protection_type, p.protection_level) }}</el-tag>
            <el-tag type="info" effect="plain">{{ title('asset_classes', p.asset_class) }}</el-tag>
            <el-tag v-if="p.autocall" type="info" effect="plain">автоколл</el-tag>
            <el-tag :type="p.investor_access === 'retail' ? 'success' : 'info'" effect="plain">{{ title('investor_access', p.investor_access) }}</el-tag>
            <el-tag v-for="t in p.tags" :key="t" type="warning" effect="light">#{{ t }}</el-tag>
            <el-tag v-if="p.deleted_at" type="danger">удалён {{ formatDateTime(p.deleted_at) }} ({{ p.deleted_by }})</el-tag>
          </div>
        </div>
        <div class="head-actions">
          <el-button :type="inCompare(p.id) ? 'primary' : 'default'" plain @click="toggle">
            <el-icon><Files /></el-icon>&nbsp;{{ inCompare(p.id) ? 'В сравнении' : 'К сравнению' }}
          </el-button>
          <el-button v-if="compare.ids.length > 1" @click="$router.push('/market/compare')">Сравнить ({{ compare.ids.length }})</el-button>
          <el-dropdown v-if="isOperator" trigger="click">
            <el-button><el-icon><MoreFilled /></el-icon></el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="downloadJson">Скачать карточку JSON</el-dropdown-item>
                <el-dropdown-item v-if="!p.deleted_at" divided @click="remove">Удалить выпуск</el-dropdown-item>
                <el-dropdown-item v-else divided @click="restore">Восстановить</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div class="facts">
        <div class="fact accent">
          <div class="fl">Ориентир дохода</div>
          <div class="fv">{{ pct(p.target_yield_pa) }}<small v-if="p.target_yield_pa != null"> год.</small></div>
        </div>
        <div class="fact">
          <div class="fl">Умеренный сценарий</div>
          <div class="fv">{{ pct(p.moderate_pa) }}</div>
          <div v-if="p.moderate_compound_pa != null && p.moderate_compound_pa !== p.moderate_pa" class="fh">
            слож. % {{ pct(p.moderate_compound_pa) }}
          </div>
        </div>
        <div class="fact"><div class="fl">Срок</div><div class="fv">{{ years(p.tenor_years) }}</div><div class="fh">{{ formatDate(p.placement_date) }} → {{ formatDate(p.maturity_date) }}</div></div>
        <div class="fact"><div class="fl">Защита капитала</div><div class="fv">{{ protectionLabel(p.protection_type, p.protection_level) }}</div></div>
        <div class="fact"><div class="fl">Цена размещения</div><div class="fv">{{ p.issue_price_pct != null ? pct(p.issue_price_pct) : '—' }}</div><div class="fh">{{ d.pricing?.currency || '' }}</div></div>
        <div class="fact"><div class="fl">Риск-рейтинг</div><div class="fv">{{ p.risk_rating ? `${p.risk_rating} из 7` : '—' }}</div></div>
        <div class="fact"><div class="fl">Мин. сумма</div><div class="fv sm">{{ d.pricing?.min_investment ? money(d.pricing.min_investment, d.pricing.currency) : '—' }}</div></div>
        <div class="fact">
          <div class="fl">Наша маржа</div>
          <div class="fv">{{ lastValuation ? pct(lastValuation.margin_pa) : '—' }}<small v-if="lastValuation?.margin_pa != null"> год.</small></div>
          <div class="fh">{{ lastValuation ? `за срок ${pct(lastValuation.margin_pct)} · ${formatDate(lastValuation.valued_at)}` : 'оценки нет' }}</div>
        </div>
      </div>

      <el-tabs v-model="tab" class="tabs">
        <el-tab-pane label="Условия" name="terms">
          <div class="cols">
            <div class="col">
              <section v-if="d.texts?.description" class="summary">
                <p>{{ d.texts.description }}</p>
              </section>

              <section>
                <h4>Конструкция</h4>
                <dl>
                  <dt>Вид продукта</dt>
                  <dd>
                    {{ typeTitle(p.product_type) }}
                    <el-popover v-if="ptype" placement="right" :width="420" trigger="hover">
                      <template #reference><el-icon class="help"><QuestionFilled /></el-icon></template>
                      <p class="pop-p"><b>Что это.</b> {{ ptype.description }}</p>
                      <p class="pop-p"><b>Как распознать.</b> {{ ptype.identify }}</p>
                      <p class="pop-p"><b>Риски.</b> {{ ptype.risks }}</p>
                    </el-popover>
                  </dd>
                  <template v-if="d.classification.subtype"><dt>Подвид</dt><dd>{{ d.classification.subtype }}</dd></template>
                  <template v-if="d.classification.mechanics"><dt>Механика по документу</dt><dd>{{ d.classification.mechanics }}</dd></template>
                  <dt>Юридическая форма</dt><dd>{{ title('legal_forms', d.legal_form) }}<div v-if="d.texts?.legal_form" class="note">{{ d.texts.legal_form }}</div></dd>
                </dl>
              </section>

              <section>
                <h4>Базовый актив</h4>
                <p class="text">{{ d.underlying.description || '—' }}</p>
                <el-table v-if="d.underlying.items?.length" :data="d.underlying.items" size="small" border>
                  <el-table-column label="Код" width="110">
                    <template #default="{ row }">
                      <router-link :to="{ path: '/market/products', query: { underlying: row.code } }" class="mono">{{ row.code }}</router-link>
                    </template>
                  </el-table-column>
                  <el-table-column prop="name" label="Название" min-width="140" />
                  <el-table-column label="Вид" width="130"><template #default="{ row }">{{ title('underlying_kinds', row.kind) }}</template></el-table-column>
                  <el-table-column prop="isin" label="ISIN" width="130"><template #default="{ row }"><span class="mono">{{ row.isin || '' }}</span></template></el-table-column>
                  <el-table-column v-if="d.underlying.items.some((i) => i.weight_pct != null)" label="Вес" width="70" align="right">
                    <template #default="{ row }">{{ pct(row.weight_pct) }}</template>
                  </el-table-column>
                </el-table>
              </section>

              <section>
                <h4>Доход</h4>
                <dl>
                  <template v-if="d.income?.description"><dt>Доход / купон</dt><dd class="text">{{ d.income.description }}</dd></template>
                  <template v-if="d.income?.target_yield_text"><dt>Заявленный ориентир</dt><dd class="text">{{ d.income.target_yield_text }}</dd></template>
                  <template v-if="d.income?.coupon_frequency"><dt>Периодичность выплат</dt><dd>{{ d.income.coupon_frequency }}</dd></template>
                  <dt>Автоотзыв</dt>
                  <dd>
                    {{ d.income?.autocall === true ? 'есть' : d.income?.autocall === false ? 'нет' : 'не указано' }}
                    <div v-if="d.income?.autocall_description" class="note">{{ d.income.autocall_description }}</div>
                  </dd>
                </dl>
              </section>

              <section v-if="termRows.length">
                <h4>Параметры выплат (для оценки)</h4>
                <el-table :data="termRows" size="small" border :show-header="false">
                  <el-table-column prop="label" min-width="200" />
                  <el-table-column prop="value" min-width="120" />
                </el-table>
              </section>
            </div>

            <div class="col">
              <section>
                <h4>Сценарии паспорта</h4>
                <div class="scen">
                  <div v-for="s in scenarios" :key="s.label" class="scen-item">
                    <div class="fl">{{ s.label }}</div>
                    <div class="sv" :class="{ neg: (s.value ?? 0) < 0 }">{{ pct(s.value) }}</div>
                  </div>
                </div>
                <div class="note">
                  Метод: {{ d.scenarios?.method ? title('yield_methods', d.scenarios.method) : 'не указан (как правило, простой процент)' }}.
                  <span v-if="p.moderate_compound_pa != null">В пересчёте на сложный процент умеренный сценарий — {{ pct(p.moderate_compound_pa) }} годовых.</span>
                </div>
              </section>

              <section>
                <h4>Даты, цена и объём</h4>
                <dl>
                  <dt>Начало размещения</dt><dd>{{ formatDate(p.placement_date) }}</dd>
                  <dt>Погашение (план)</dt><dd>{{ formatDate(p.maturity_date) }}</dd>
                  <template v-if="d.dates?.book_period"><dt>Сбор заявок</dt><dd>{{ d.dates.book_period }}</dd></template>
                  <dt>Цена размещения</dt><dd>{{ d.pricing?.issue_price_text || pct(p.issue_price_pct) }}</dd>
                  <dt>Номинал</dt><dd>{{ d.pricing?.nominal_text || num(d.pricing?.nominal) }}</dd>
                  <dt>Минимальная сумма</dt><dd>{{ d.pricing?.min_investment_text || money(d.pricing?.min_investment, d.pricing?.currency) }}</dd>
                  <dt>Валюта</dt><dd>{{ d.pricing?.currency || '—' }}<div v-if="d.pricing?.currency_text" class="note">{{ d.pricing.currency_text }}</div></dd>
                  <template v-if="d.volume?.issue_amount"><dt>Объём выпуска</dt><dd>{{ money(d.volume.issue_amount, d.pricing?.currency) }}</dd></template>
                  <template v-if="d.volume?.placed_amount || d.volume?.placed_quantity">
                    <dt>Размещено</dt>
                    <dd>{{ money(d.volume?.placed_amount, d.pricing?.currency) }}<span v-if="d.volume?.placed_quantity" class="muted"> · {{ num(d.volume.placed_quantity, 0) }} шт.</span></dd>
                  </template>
                </dl>
              </section>

              <section>
                <h4>Для инвестора</h4>
                <dl>
                  <template v-if="d.texts?.investor_view"><dt>Ожидание инвестора</dt><dd class="text">{{ d.texts.investor_view }}</dd></template>
                  <template v-if="d.texts?.key_risks"><dt>Ключевые риски</dt><dd class="text">{{ d.texts.key_risks }}</dd></template>
                  <template v-if="d.texts?.costs"><dt>Издержки</dt><dd class="text">{{ d.texts.costs }}</dd></template>
                  <template v-if="d.texts?.early_exit"><dt>Досрочный выход</dt><dd class="text">{{ d.texts.early_exit }}</dd></template>
                </dl>
              </section>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`Оценка и маржа${p.valuations.length ? ` (${p.valuations.length})` : ''}`" name="valuation">
          <div class="cols">
            <div class="col">
              <section>
                <h4>Наши оценки</h4>
                <p class="note">
                  Маржа эмитента = цена размещения − теоретическая стоимость продукта (в % номинала); годовая — делённая на срок.
                  Оценки видят все пользователи; добавлять может оператор, в том числе через API.
                </p>
                <el-table :data="p.valuations" size="small" border empty-text="Оценок пока нет">
                  <el-table-column label="Дата" width="96"><template #default="{ row }">{{ formatDate(row.valued_at) }}</template></el-table-column>
                  <el-table-column label="Стоимость" width="90" align="right"><template #default="{ row }">{{ pct(row.fair_value_pct) }}</template></el-table-column>
                  <el-table-column label="Цена" width="80" align="right"><template #default="{ row }">{{ pct(row.issue_price_pct) }}</template></el-table-column>
                  <el-table-column label="Маржа" width="80" align="right"><template #default="{ row }"><b>{{ pct(row.margin_pct) }}</b></template></el-table-column>
                  <el-table-column label="Год." width="74" align="right"><template #default="{ row }">{{ pct(row.margin_pa) }}</template></el-table-column>
                  <el-table-column label="Модель / комментарий" min-width="160">
                    <template #default="{ row }">
                      <div>{{ row.model || '' }}</div>
                      <div class="note">{{ row.comment || '' }}</div>
                      <div v-if="Object.keys(row.inputs || {}).length" class="note mono">{{ inputsText(row.inputs) }}</div>
                    </template>
                  </el-table-column>
                  <el-table-column prop="created_by" label="Автор" width="100" />
                  <el-table-column v-if="isOperator" width="48">
                    <template #default="{ row }">
                      <el-button text type="danger" size="small" @click="removeValuation(row)"><el-icon><Delete /></el-icon></el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </section>
              <section v-if="isOperator && !p.deleted_at">
                <h4>Добавить оценку</h4>
                <el-form :model="vform" label-width="190px" size="small" class="vform">
                  <el-form-item label="Дата оценки"><el-date-picker v-model="vform.valued_at" value-format="YYYY-MM-DD" format="DD.MM.YYYY" /></el-form-item>
                  <el-form-item label="Теор. стоимость, % ном." required><el-input-number v-model="vform.fair_value_pct" :min="0" :max="1000" :precision="2" :step="0.5" /></el-form-item>
                  <el-form-item label="Цена для клиента, % ном."><el-input-number v-model="vform.issue_price_pct" :min="0" :max="1000" :precision="2" :step="0.5" /></el-form-item>
                  <el-form-item label="Срок, лет"><el-input-number v-model="vform.tenor_years" :min="0.01" :max="50" :precision="2" :step="0.25" /></el-form-item>
                  <el-form-item label="Модель / метод"><el-input v-model="vform.model" placeholder="Монте-Карло, Блэк–Шоулз, реплика…" /></el-form-item>
                  <el-form-item label="Волатильность, %"><el-input-number v-model="vform.vol" :min="0" :max="500" :precision="1" /></el-form-item>
                  <el-form-item label="Безрисковая ставка, %"><el-input-number v-model="vform.rate" :min="-10" :max="100" :precision="2" /></el-form-item>
                  <el-form-item label="Комментарий"><el-input v-model="vform.comment" type="textarea" :rows="2" /></el-form-item>
                  <el-form-item>
                    <div class="preview" v-if="vform.fair_value_pct != null && (vform.issue_price_pct ?? p.issue_price_pct) != null">
                      Маржа: <b>{{ pct(previewMargin) }}</b> за срок<span v-if="previewMarginPa != null">, <b>{{ pct(previewMarginPa) }}</b> годовых</span>
                    </div>
                    <el-button type="primary" :loading="saving" :disabled="vform.fair_value_pct == null" @click="saveValuation">Сохранить оценку</el-button>
                  </el-form-item>
                </el-form>
              </section>
            </div>
            <div class="col">
              <section>
                <h4>Заметки аналитика</h4>
                <el-form label-width="120px" size="small">
                  <el-form-item label="Оценка">
                    <el-select v-model="aform.score" :disabled="!isOperator" clearable placeholder="К1–К5" style="width: 160px">
                      <el-option v-for="k in ['К1', 'К2', 'К3', 'К4', 'К5']" :key="k" :label="k" :value="k" />
                    </el-select>
                  </el-form-item>
                  <el-form-item label="Комментарий">
                    <el-input v-model="aform.comment" :disabled="!isOperator" type="textarea" :rows="4" placeholder="Идеи для своих выпусков, наблюдения…" />
                  </el-form-item>
                  <el-form-item label="Метки">
                    <el-select v-model="aform.tags" :disabled="!isOperator" multiple filterable allow-create default-first-option placeholder="идея, конкурент-лидер…" style="width: 100%" />
                  </el-form-item>
                  <el-form-item v-if="isOperator">
                    <el-button type="primary" :loading="savingAnalyst" @click="saveAnalyst">Сохранить заметки</el-button>
                  </el-form-item>
                </el-form>
              </section>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`Документы и ссылки (${p.documents.length + (d.links?.length || 0)})`" name="docs">
          <section>
            <div class="row-between">
              <h4>Документы</h4>
              <el-upload
                v-if="isOperator && !p.deleted_at"
                :show-file-list="false"
                :http-request="uploadDoc"
                accept=".pdf,.docx,.doc,.xlsx,.pptx,.png,.jpg,.jpeg,.txt,.md,.html,.htm"
                multiple
              >
                <el-button size="small" :loading="uploading"><el-icon><Upload /></el-icon>&nbsp;Прикрепить файл</el-button>
              </el-upload>
            </div>
            <el-table :data="p.documents" size="small" border empty-text="Документов нет">
              <el-table-column label="Документ" min-width="240">
                <template #default="{ row }">
                  <el-link type="primary" @click="openDoc(row)"><el-icon><Document /></el-icon>&nbsp;{{ row.title }}</el-link>
                  <div class="note mono">{{ row.filename }}</div>
                </template>
              </el-table-column>
              <el-table-column label="Вид" width="170"><template #default="{ row }">{{ title('document_kinds', row.kind) }}</template></el-table-column>
              <el-table-column label="Размер" width="90" align="right"><template #default="{ row }">{{ fileSize(row.size) }}</template></el-table-column>
              <el-table-column label="Первоисточник" width="120">
                <template #default="{ row }"><el-link v-if="row.source_url" :href="row.source_url" target="_blank" rel="noopener noreferrer">открыть ↗</el-link></template>
              </el-table-column>
              <el-table-column label="Загружен" width="150"><template #default="{ row }">{{ formatDate(row.uploaded_at) }} · {{ row.uploaded_by }}</template></el-table-column>
              <el-table-column v-if="isOperator" width="48">
                <template #default="{ row }">
                  <el-button text type="danger" size="small" @click="removeDoc(row)"><el-icon><Delete /></el-icon></el-button>
                </template>
              </el-table-column>
            </el-table>
          </section>
          <section v-if="d.links?.length">
            <h4>Ссылки на источники</h4>
            <ul class="links">
              <li v-for="l in d.links" :key="l.url">
                <el-tag size="small" type="info" effect="plain">{{ title('link_kinds', l.kind) }}</el-tag>
                <a :href="l.url" target="_blank" rel="noopener noreferrer">{{ l.title || l.url }}</a>
              </li>
            </ul>
          </section>
        </el-tab-pane>

        <el-tab-pane label="Качество данных" name="quality">
          <dl class="quality">
            <dt>Подтверждение (страницы документов)</dt><dd class="text">{{ d.quality?.sources || '—' }}</dd>
            <dt>Расхождения</dt><dd class="text">{{ d.quality?.discrepancies || '—' }}</dd>
            <dt>Пробелы</dt><dd class="text">{{ d.quality?.gaps || '—' }}</dd>
          </dl>
          <div v-if="p.last_import" class="note">
            Последнее обновление из загрузки «{{ p.last_import.filename || p.last_import.source || p.last_import.id.slice(0, 8) }}»
            от {{ formatDateTime(p.last_import.created_at) }} ({{ p.last_import.created_by }}).
            <router-link :to="`/data/catalog/imports/${p.last_import.id}`">Подробнее</router-link>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`История (${p.revision_count})`" name="history" lazy>
          <el-timeline v-loading="revLoading" class="timeline">
            <el-timeline-item v-for="r in revisions" :key="r.version" :timestamp="`${formatDateTime(r.changed_at)} · ${r.changed_by}`" placement="top">
              <div><b>Версия {{ r.version }}</b> — {{ REVISION_ACTIONS[r.action] || r.action }}<span v-if="r.import_id" class="muted"> (загрузка)</span></div>
              <el-table v-if="r.changes && Object.keys(r.changes).length" :data="changeRows(r)" size="small" border class="changes">
                <el-table-column prop="field" label="Поле" width="230" />
                <el-table-column label="Было" min-width="180"><template #default="{ row }"><span class="old">{{ row.old }}</span></template></el-table-column>
                <el-table-column label="Стало" min-width="180"><template #default="{ row }"><span class="new">{{ row.new }}</span></template></el-table-column>
              </el-table>
            </el-timeline-item>
          </el-timeline>
        </el-tab-pane>

        <el-tab-pane label="JSON" name="json" lazy>
          <p class="note">Карточка в формате загрузки spm.products.v1 — можно взять за образец для своих файлов.</p>
          <pre class="json">{{ JSON.stringify(d, null, 2) }}</pre>
        </el-tab-pane>
      </el-tabs>

      <el-card v-if="p.similar.length" shadow="never" class="similar">
        <template #header><b>Похожие выпуски</b> <span class="muted">— тот же вид продукта, общие базовые активы, близкий срок</span></template>
        <el-table :data="p.similar" size="small" @row-click="(r: any) => $router.push(`/market/products/${r.id}`)" class="clickable">
          <el-table-column label="Выпуск" min-width="220">
            <template #default="{ row }"><span class="dot" :style="{ background: issuerColor(row.issuer_group) }" /><b>{{ row.issuer_group }}</b> {{ row.name || row.series }}</template>
          </el-table-column>
          <el-table-column label="Активы" min-width="150"><template #default="{ row }"><span class="mono">{{ row.underlying_codes.slice(0, 5).join(', ') }}</span></template></el-table-column>
          <el-table-column label="Защита" width="130"><template #default="{ row }">{{ protectionLabel(row.protection_type, row.protection_level) }}</template></el-table-column>
          <el-table-column label="Срок" width="80" align="right"><template #default="{ row }">{{ years(row.tenor_years) }}</template></el-table-column>
          <el-table-column label="Ориентир" width="90" align="right"><template #default="{ row }"><b>{{ pct(row.target_yield_pa) }}</b></template></el-table-column>
          <el-table-column label="Размещение" width="104"><template #default="{ row }">{{ formatDate(row.placement_date) }}</template></el-table-column>
          <el-table-column label="Статус" width="130"><template #default="{ row }">{{ title('statuses', row.status) }}</template></el-table-column>
        </el-table>
      </el-card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox, type UploadRequestOptions } from 'element-plus'
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getPlatform, Role } from '@spm/platform'

import { api, type Card, type DocumentInfo, type ProductDetail, type Revision, type Valuation } from '../api'
import { issuerColor } from '../charts'
import { compare, COMPARE_MAX, inCompare, toggleCompare } from '../compare'
import { fileSize, formatDate, formatDateTime, money, num, pct, years } from '../format'
import { fieldLabel, REVISION_ACTIONS, show, TERM_LABELS } from '../labels'
import { loadReference, PROTECTION_TAG, protectionLabel, STATUS_TAG, title, typeTitle, useReference } from '../ref'

const route = useRoute()
const router = useRouter()
const platform = getPlatform()
const isOperator = platform.canWrite('catalog')
const reference = useReference()

const p = ref<ProductDetail | null>(null)
const loading = ref(false)
const error = ref('')
const tab = ref('terms')
const revisions = ref<Revision[]>([])
const revLoading = ref(false)
const saving = ref(false)
const savingAnalyst = ref(false)
const uploading = ref(false)

const d = computed<Card>(() => p.value!.data)
const ptype = computed(() => reference.ref?.product_types.find((t) => t.code === p.value?.product_type))
const lastValuation = computed<Valuation | null>(() => p.value?.valuations[0] ?? null)

const vform = reactive({
  valued_at: new Date().toISOString().slice(0, 10),
  fair_value_pct: null as number | null,
  issue_price_pct: null as number | null,
  tenor_years: null as number | null,
  model: '',
  vol: null as number | null,
  rate: null as number | null,
  comment: '',
})
const aform = reactive({ score: '' as string | null, comment: '' as string | null, tags: [] as string[] })

const previewMargin = computed(() => {
  const price = vform.issue_price_pct ?? p.value?.issue_price_pct
  return vform.fair_value_pct != null && price != null ? price - vform.fair_value_pct : null
})
const previewMarginPa = computed(() => {
  const t = vform.tenor_years ?? p.value?.tenor_years
  return previewMargin.value != null && t ? previewMargin.value / t : null
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadReference()
    p.value = await api.product(route.params.id as string)
    aform.score = p.value.data.analyst?.score ?? ''
    aform.comment = p.value.data.analyst?.comment ?? ''
    aform.tags = [...(p.value.data.tags ?? [])]
    vform.issue_price_pct = p.value.issue_price_pct
    vform.tenor_years = p.value.tenor_years
    revisions.value = []
    if (tab.value === 'history') loadRevisions()
  } catch (e: any) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function loadRevisions() {
  if (!p.value) return
  revLoading.value = true
  try {
    revisions.value = await api.revisions(p.value.id)
  } finally {
    revLoading.value = false
  }
}

watch(() => route.params.id, (id) => id && load(), { immediate: true })
watch(tab, (t) => t === 'history' && !revisions.value.length && loadRevisions())

const termRows = computed(() =>
  Object.entries(d.value.terms ?? {}).map(([k, v]) => ({
    label: TERM_LABELS[k] ?? k,
    value: typeof v === 'boolean' ? (v ? 'да' : 'нет') : typeof v === 'number' ? num(v, 4) : v,
  })),
)

const scenarios = computed(() => [
  { label: 'Стресс', value: d.value.scenarios?.stress_pa ?? null },
  { label: 'Негативный', value: d.value.scenarios?.negative_pa ?? null },
  { label: 'Умеренный', value: d.value.scenarios?.moderate_pa ?? null },
  { label: 'Позитивный', value: d.value.scenarios?.positive_pa ?? null },
])

function changeRows(r: Revision) {
  return Object.entries(r.changes ?? {}).map(([k, v]) => ({ field: fieldLabel(k), old: show(v.old), new: show(v.new) }))
}

function inputsText(inputs: Record<string, unknown>): string {
  const names: Record<string, string> = { vol: 'σ', rate: 'r', tenor_years: 'T' }
  return Object.entries(inputs).map(([k, v]) => `${names[k] ?? k}=${v}`).join(' · ')
}

function back() {
  if (window.history.length > 1) router.back()
  else router.push('/market/products')
}

function toggle() {
  if (!toggleCompare(p.value!.id)) ElMessage.warning(`Сравнить можно не более ${COMPARE_MAX} выпусков`)
}

async function saveValuation() {
  saving.value = true
  try {
    const inputs: Record<string, number> = {}
    if (vform.vol != null) inputs.vol = vform.vol
    if (vform.rate != null) inputs.rate = vform.rate
    await api.addValuation(p.value!.id, {
      valued_at: vform.valued_at,
      fair_value_pct: vform.fair_value_pct,
      issue_price_pct: vform.issue_price_pct,
      tenor_years: vform.tenor_years,
      model: vform.model || null,
      inputs,
      comment: vform.comment || null,
    })
    ElMessage.success('Оценка сохранена')
    vform.fair_value_pct = null
    vform.comment = ''
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

async function removeValuation(v: Valuation) {
  await ElMessageBox.confirm(`Удалить оценку от ${formatDate(v.valued_at)}?`, 'Удаление', { type: 'warning' })
  try {
    await api.deleteValuation(v.id)
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function saveAnalyst() {
  savingAnalyst.value = true
  try {
    p.value = await api.editAnalyst(p.value!.id, { score: aform.score || null, comment: aform.comment || null, tags: aform.tags })
    ElMessage.success('Заметки сохранены')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    savingAnalyst.value = false
  }
}

async function uploadDoc(options: UploadRequestOptions) {
  uploading.value = true
  try {
    const form = new FormData()
    form.append('file', options.file)
    await api.uploadDocument(p.value!.id, form)
    ElMessage.success(`Прикреплён: ${options.file.name}`)
    await load()
  } catch (e: any) {
    ElMessage.error(`${options.file.name}: ${e.message}`)
  } finally {
    uploading.value = false
  }
}

async function openDoc(doc: DocumentInfo) {
  try {
    await api.openDocument(doc)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function removeDoc(doc: DocumentInfo) {
  await ElMessageBox.confirm(`Открепить документ «${doc.title}»?`, 'Документ', { type: 'warning' })
  try {
    await api.deleteDocument(doc.id)
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function remove() {
  await ElMessageBox.confirm('Выпуск пропадёт из каталога и сводки. Восстановить можно из карточки (по прямой ссылке).', 'Удалить выпуск?', {
    type: 'warning',
    confirmButtonText: 'Удалить',
  })
  try {
    await api.deleteProduct(p.value!.id)
    ElMessage.success('Выпуск удалён')
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function restore() {
  try {
    p.value = await api.restoreProduct(p.value!.id)
    ElMessage.success('Выпуск восстановлен')
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

function downloadJson() {
  const blob = new Blob([JSON.stringify({ format: 'spm.products.v1', mode: 'upsert', products: [d.value] }, null, 2)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${(p.value!.isin || p.value!.key).replace(/[^\wА-Яа-я.-]+/g, '_')}.json`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}
.head h2 {
  margin: 4px 0;
}
.crumbs {
  margin-top: 6px;
  display: flex;
  align-items: center;
  gap: 6px;
}
.ids {
  display: flex;
  gap: 14px;
  color: #555;
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.head-actions {
  display: flex;
  gap: 8px;
}
.dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-right: 4px;
}
.facts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  margin: 16px 0;
}
.fact {
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 10px 14px;
}
.fact.accent {
  border-color: #9dc8f7;
  background: #f3f8fe;
}
.fl {
  font-size: 12px;
  color: #666;
}
.fv {
  font-size: 20px;
  font-weight: 600;
  margin-top: 2px;
  white-space: nowrap;
}
.fv.sm {
  font-size: 16px;
}
.fv small {
  font-size: 12px;
  font-weight: 400;
  color: #666;
}
.fh {
  font-size: 11px;
  color: #666;
  margin-top: 2px;
}
.tabs {
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 4px 16px 16px;
}
.cols {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(440px, 1fr));
  gap: 8px 32px;
}
section {
  margin-bottom: 18px;
}
section h4 {
  margin: 10px 0 8px;
  font-size: 14px;
  color: #1f4e79;
}
.summary {
  background: #f7f9fc;
  border-left: 3px solid #257de0;
  padding: 4px 14px;
  border-radius: 4px;
}
.summary p {
  margin: 8px 0;
  line-height: 1.5;
}
dl {
  display: grid;
  grid-template-columns: 180px 1fr;
  gap: 6px 12px;
  margin: 0;
  font-size: 13px;
}
dt {
  color: #666;
}
dd {
  margin: 0;
}
.text {
  white-space: pre-line;
  line-height: 1.45;
}
.note {
  font-size: 12px;
  color: #777;
  margin-top: 2px;
  line-height: 1.4;
}
.help {
  vertical-align: middle;
  color: #999;
  cursor: help;
}
.pop-p {
  margin: 0 0 8px;
  font-size: 13px;
  line-height: 1.45;
}
.scen {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin-bottom: 6px;
}
.scen-item {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 8px 10px;
}
.sv {
  font-size: 17px;
  font-weight: 600;
}
.sv.neg {
  color: #c62828;
}
.vform {
  max-width: 560px;
}
.preview {
  margin-right: 16px;
  font-size: 13px;
}
.row-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.links {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 6px;
  font-size: 13px;
}
.links a {
  margin-left: 8px;
  word-break: break-all;
}
.quality {
  grid-template-columns: 240px 1fr;
  margin: 8px 0 16px;
}
.timeline {
  margin-top: 12px;
}
.changes {
  margin-top: 6px;
}
.old {
  color: #a33;
  white-space: pre-line;
}
.new {
  color: #1b6b2a;
  white-space: pre-line;
}
.similar {
  margin-top: 16px;
}
.clickable :deep(tr) {
  cursor: pointer;
}
</style>
