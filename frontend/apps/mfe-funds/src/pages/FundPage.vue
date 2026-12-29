<template>
  <div v-loading="loading" class="fund">
    <el-alert v-if="error" type="error" :title="error" show-icon :closable="false" />
    <template v-if="f">
      <div class="head">
        <div class="head-main">
          <el-button text @click="back"><el-icon><ArrowLeft /></el-icon>&nbsp;Назад</el-button>
          <div class="crumbs">
            <span class="dot" :style="{ background: companyColor(f.management_company) }" />
            <router-link :to="{ path: PATHS.catalog, query: { management_company: f.management_company } }" class="company">{{ f.management_company }}</router-link>
            <span v-if="d.management_company_full" class="muted">· {{ d.management_company_full }}</span>
          </div>
          <h2>{{ f.name }}</h2>
          <div class="ids">
            <span v-if="f.isin">ISIN {{ f.isin }}</span>
            <span v-if="f.ticker">тикер {{ f.ticker }}</span>
            <span v-if="f.reg_number">правила № {{ f.reg_number }}</span>
            <span v-if="f.investfunds_id">investfunds № {{ f.investfunds_id }}</span>
            <span class="muted">ключ {{ f.key }}</span>
          </div>
          <div class="tags">
            <el-tag effect="plain">{{ title('fund_types', f.fund_type) }}</el-tag>
            <el-tag type="info" effect="plain"><span class="dot sm" :style="{ background: classColor(f.asset_class) }" />{{ title('asset_classes', f.asset_class) }}</el-tag>
            <el-tag :type="STATUS_TAG[f.status]" effect="plain">{{ title('statuses', f.status) }}</el-tag>
            <el-tag v-if="f.management_style" type="info" effect="plain">{{ title('management_styles', f.management_style) }}</el-tag>
            <el-tag :type="paysOut(f.payout_policy) ? 'primary' : 'info'" effect="plain">Выплаты: {{ title('payout_policies', f.payout_policy).toLowerCase() }}</el-tag>
            <el-tag v-if="f.investor_access !== 'undisclosed'" type="info" effect="plain">{{ title('investor_access', f.investor_access) }}</el-tag>
            <el-tag v-if="f.uk_link_status === 'unconfirmed'" type="warning" effect="light">Ссылка на УК не подтверждена полностью</el-tag>
            <el-tag v-for="t in f.tags" :key="t" type="warning" effect="light">#{{ t }}</el-tag>
            <el-tag v-if="f.deleted_at" type="danger">удалён {{ formatDateTime(f.deleted_at) }} ({{ f.deleted_by }})</el-tag>
          </div>
        </div>
        <div class="head-actions">
          <el-button :type="inCompare(f.id) ? 'primary' : 'default'" plain @click="toggle">
            <el-icon><Files /></el-icon>&nbsp;{{ inCompare(f.id) ? 'В сравнении' : 'К сравнению' }}
          </el-button>
          <el-button v-if="compare.ids.length > 1" @click="$router.push(PATHS.compare)">Сравнить ({{ compare.ids.length }})</el-button>
          <el-dropdown trigger="click">
            <el-button><el-icon><MoreFilled /></el-icon></el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="downloadJson">Скачать карточку (JSON для загрузки)</el-dropdown-item>
                <template v-if="isOperator">
                  <el-dropdown-item v-if="!f.deleted_at" divided @click="remove">Удалить фонд</el-dropdown-item>
                  <el-dropdown-item v-else divided @click="restore">Восстановить</el-dropdown-item>
                </template>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div class="period-row">
        <PeriodSelect
          :model-value="periodCode"
          :periods="ownPeriods"
          :counts="false"
          label="Показатели за"
          @update:model-value="setPeriod"
        />
        <span v-if="sel?.start && sel?.end" class="muted">{{ formatDate(sel.start) }} – {{ formatDate(sel.end) }}</span>
        <span v-if="sel?.from_first_price" class="muted">С первой оценки пая. Доходность не входит в среднее и рейтинг за период.</span>
      </div>

      <div class="facts">
        <div class="fact">
          <div class="fl">СЧА</div>
          <div class="fv">{{ money(f.nav_mln) }}</div>
          <div class="fh">на {{ formatDate(f.as_of) }}<span v-if="f.nav_rank"> · место {{ f.nav_rank }}</span></div>
        </div>
        <div class="fact accent">
          <div class="fl">Доходность с учётом выплат</div>
          <div class="fv" :class="signClass(sel?.return_total_pct)">{{ pct(effTotal(sel)) }}</div>
          <div class="fh">
            пай {{ pct(sel?.return_unit_pct) }}<span v-if="paysOut(f.payout_policy)"> · выплаты {{ pct(sel?.payouts_pct) }}</span>
          </div>
        </div>
        <div class="fact">
          <div class="fl">Чистый приток</div>
          <div class="fv" :class="signClass(sel?.flow_mln)">{{ money(sel?.flow_mln, { signed: true }) }}</div>
          <div class="fh">{{ sel?.title || '' }}</div>
        </div>
        <div class="fact">
          <div class="fl">Прибыль фонда</div>
          <div class="fv" :class="signClass(sel?.profit_mln)">{{ money(sel?.profit_mln, { signed: true }) }}</div>
          <div class="fh">ΔСЧА − приток + выплаты</div>
        </div>
        <div class="fact">
          <div class="fl">TER, % в год</div>
          <div class="fv">{{ pct(f.ter_pct) }}</div>
          <div class="fh">УК {{ pct(f.management_fee_pct) }} · инфр. {{ pct(f.infrastructure_fee_pct) }} · прочие {{ pct(f.other_fee_pct) }}</div>
        </div>
        <div class="fact">
          <div class="fl">Среди фондов класса</div>
          <div class="fv sm">{{ f.peers.rank_return ? `${f.peers.rank_return} из ${f.peers.count_return}` : '–' }}</div>
          <div class="fh">место по доходности; медиана {{ pct(f.peers.median_return_total_pct) }}</div>
        </div>
      </div>

      <el-tabs v-model="tab" class="tabs">
        <el-tab-pane label="Обзор" name="overview">
          <div class="cols">
            <div class="col">
              <section>
                <h4>О фонде</h4>
                <dl>
                  <template v-if="d.classification.strategy"><dt>Тип стратегии / философия</dt><dd class="text">{{ d.classification.strategy }}</dd></template>
                  <template v-if="d.classification.benchmark"><dt>Ориентир (бенчмарк)</dt><dd>{{ d.classification.benchmark }}</dd></template>
                  <dt>Класс активов</dt>
                  <dd>
                    {{ title('asset_classes', f.asset_class) }}
                    <div v-if="classNote(f.asset_class)" class="note">{{ classNote(f.asset_class) }}</div>
                  </dd>
                  <template v-if="d.classification.specialization"><dt>Специализация</dt><dd>{{ d.classification.specialization }}</dd></template>
                  <template v-if="d.classification.geography"><dt>География</dt><dd>{{ d.classification.geography }}</dd></template>
                  <dt>Стиль управления</dt><dd>{{ title('management_styles', f.management_style) }}</dd>
                  <dt>Выплаты дохода</dt>
                  <dd>
                    {{ title('payout_policies', f.payout_policy) }}
                    <div v-if="d.payouts?.description" class="note">{{ d.payouts.description }}</div>
                  </dd>
                  <dt>Для кого</dt><dd>{{ title('investor_access', f.investor_access) }}</dd>
                  <template v-if="d.min_investment_text || d.min_investment"><dt>Минимальная сумма</dt><dd>{{ d.min_investment_text || `${num(d.min_investment)} руб.` }}</dd></template>
                  <template v-if="d.currency"><dt>Валюта пая</dt><dd>{{ d.currency }}</dd></template>
                  <template v-if="d.inception_date"><dt>Дата формирования</dt><dd>{{ formatDate(d.inception_date) }}</dd></template>
                  <template v-if="d.snapshot?.unit_price"><dt>Цена пая</dt><dd>{{ fixed(d.snapshot.unit_price, 2) }} руб.</dd></template>
                  <template v-if="d.snapshot?.unit_holders"><dt>Пайщиков</dt><dd>{{ num(d.snapshot.unit_holders) }}</dd></template>
                  <template v-if="d.snapshot?.nav_rank_universe"><dt>Место по СЧА</dt><dd>{{ f.nav_rank ?? '–' }} {{ d.snapshot.nav_rank_universe }}</dd></template>
                </dl>
              </section>
              <section v-if="d.texts?.description || d.texts?.key_risks">
                <h4>Описание и риски</h4>
                <p v-if="d.texts?.description" class="text">{{ d.texts.description }}</p>
                <p v-if="d.texts?.key_risks" class="text"><b>Риски.</b> {{ d.texts.key_risks }}</p>
              </section>
              <section>
                <h4>Расходы, % в год</h4>
                <dl>
                  <dt>Вознаграждение УК</dt><dd>{{ pct(d.fees?.management_pct) }}</dd>
                  <dt>Инфраструктура</dt><dd>{{ pct(d.fees?.infrastructure_pct) }} <span class="note">спецдепозитарий, регистратор, аудитор</span></dd>
                  <dt>Прочие расходы</dt><dd>{{ pct(d.fees?.other_pct) }}</dd>
                  <dt><b>TER – всего</b></dt><dd><b>{{ pct(d.fees?.ter_pct) }}</b> <span class="note">медиана класса {{ pct(f.peers.median_ter_pct) }}</span></dd>
                  <template v-if="d.fees?.entry_fee_text"><dt>Надбавки при покупке</dt><dd class="text">{{ d.fees.entry_fee_text }}</dd></template>
                  <template v-if="d.fees?.exit_fee_text"><dt>Скидки при погашении</dt><dd class="text">{{ d.fees.exit_fee_text }}</dd></template>
                  <template v-if="d.fees?.note"><dt>Примечание</dt><dd class="text">{{ d.fees.note }}</dd></template>
                </dl>
              </section>
            </div>
            <div class="col">
              <section>
                <h4>Среди фондов класса «{{ title('asset_classes', f.asset_class) }}» ({{ fundTypeShort(f.fund_type) }}, {{ f.peers.count }} фондов)</h4>
                <el-table :data="peerRows" size="small" border>
                  <el-table-column prop="label" label="Показатель" min-width="170" />
                  <el-table-column label="Фонд" width="110" align="right"><template #default="{ row }"><b>{{ row.own }}</b></template></el-table-column>
                  <el-table-column prop="median" label="Медиана класса" width="120" align="right" />
                  <el-table-column prop="rank" label="Место" width="90" align="center" />
                </el-table>
                <div class="note">Период – «{{ sel?.title || periodCode }}»; места – от большего к меньшему, по TER – от меньшего; «из N» – сколько фондов класса дали показатель за период.</div>
                <div v-if="f.peers.count_return * 4 < f.peers.count" class="note warn">
                  Доходность за этот период есть только у {{ f.peers.count_return }} из {{ f.peers.count }} фондов класса – медиана и место по доходности мало что говорят.
                </div>
              </section>
              <section v-if="d.links?.length">
                <h4>Ссылки</h4>
                <ul class="links">
                  <li v-for="l in d.links" :key="l.url">
                    <el-tag size="small" type="info" effect="plain">{{ title('link_kinds', l.kind) }}</el-tag>
                    <a :href="l.url" :title="l.url" target="_blank" rel="noopener noreferrer">{{ linkText(l) }}</a>
                  </li>
                </ul>
              </section>
              <section>
                <h4>Заметки аналитика</h4>
                <el-form label-width="110px" size="small">
                  <el-form-item label="Оценка">
                    <el-input v-model="aform.score" :disabled="!isOperator" maxlength="100" placeholder="например: кандидат на полку" />
                  </el-form-item>
                  <el-form-item label="Комментарий">
                    <el-input v-model="aform.comment" :disabled="!isOperator" type="textarea" :rows="4" maxlength="4000" placeholder="Наблюдения, идеи для своего фонда…" />
                  </el-form-item>
                  <el-form-item label="Метки">
                    <el-select v-model="aform.tags" :disabled="!isOperator" multiple filterable allow-create default-first-option placeholder="конкурент, идея…" style="width: 100%" />
                  </el-form-item>
                  <el-form-item v-if="isOperator">
                    <el-button type="primary" :loading="savingAnalyst" @click="saveAnalyst">Сохранить заметки</el-button>
                  </el-form-item>
                </el-form>
              </section>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="Динамика" name="dynamics">
          <div class="charts">
            <ChartCard
              title="Доходность по кварталам"
              :subtitle="paysOut(f.payout_policy) ? '%, пай и с учётом выплат' : '%, доходность пая (фонд без выплат)'"
              :empty="!quarters.length"
              :table="quarterTable"
            >
              <EChart :option="quarterReturnOption" height="260px" />
            </ChartCard>
            <ChartCard title="Приток и отток по кварталам" subtitle="Млн руб.: синий – приток, красный – отток" :empty="!quarters.some((q) => q.flow_mln != null)" :table="quarterTable">
              <EChart :option="quarterFlowOption" height="260px" />
            </ChartCard>
            <ChartCard title="СЧА на конец квартала" subtitle="Млрд руб." :empty="!quarters.some((q) => q.nav_end_mln != null)" :table="quarterTable">
              <EChart :option="quarterNavOption" height="260px" />
            </ChartCard>
          </div>
          <section>
            <h4>Все периоды</h4>
            <el-table :data="f.periods" size="small" border class="periods">
              <el-table-column label="Период" min-width="150" fixed>
                <template #default="{ row }">
                  <b>{{ row.title }}</b>
                  <div v-if="row.start || row.end" class="note">{{ formatDate(row.start) }} – {{ formatDate(row.end) }}</div>
                </template>
              </el-table-column>
              <el-table-column label="СЧА на начало, млн" width="112" align="right"><template #default="{ row }">{{ mln(row.nav_start_mln) }}</template></el-table-column>
              <el-table-column label="СЧА на конец, млн" width="112" align="right"><template #default="{ row }">{{ mln(row.nav_end_mln) }}</template></el-table-column>
              <el-table-column label="Приток, млн" width="100" align="right"><template #default="{ row }"><span :class="signClass(row.flow_mln)">{{ smln(row.flow_mln) }}</span></template></el-table-column>
              <el-table-column label="Пай, %" width="80" align="right"><template #default="{ row }"><span :class="signClass(row.return_unit_pct)">{{ pct(row.return_unit_pct) }}</span></template></el-table-column>
              <el-table-column label="Выплаты, %" width="92" align="right"><template #default="{ row }">{{ pct(row.payouts_pct) }}</template></el-table-column>
              <el-table-column label="С выплатами, %" width="112" align="right"><template #default="{ row }"><b :class="signClass(effTotal(row))">{{ pct(effTotal(row)) }}</b></template></el-table-column>
              <el-table-column label="Выплаты, млн" width="100" align="right"><template #default="{ row }">{{ mln(row.payouts_mln) }}</template></el-table-column>
              <el-table-column label="Прибыль, млн" width="104" align="right"><template #default="{ row }"><span :class="signClass(row.profit_mln)">{{ smln(row.profit_mln) }}</span></template></el-table-column>
              <el-table-column label="Источник / примечание" min-width="220">
                <template #default="{ row }"><span class="note">{{ [row.source, row.note].filter(Boolean).join('; ') }}</span></template>
              </el-table-column>
            </el-table>
          </section>
        </el-tab-pane>

        <el-tab-pane v-if="distributions.length || paysOut(f.payout_policy)" :label="`Выплаты дохода (${distributions.length})`" name="payouts">
          <p v-if="d.payouts?.description" class="text">{{ d.payouts.description }}</p>
          <p v-if="d.payouts?.source" class="note">Источник: {{ d.payouts.source }}</p>
          <ChartCard
            v-if="distributions.length"
            title="Выплаты на пай"
            subtitle="% к цене пая на начало периода, по дате фиксации реестра"
            :table="distributionTable"
            class="pay-chart"
          >
            <EChart :option="distributionOption" height="240px" />
          </ChartCard>
          <el-table :data="distributions" size="small" border empty-text="Выплат не найдено">
            <el-table-column label="Дата фиксации" width="110"><template #default="{ row }">{{ formatDate(row.date) }}</template></el-table-column>
            <el-table-column prop="period" label="За период" width="120" />
            <el-table-column label="На пай, руб." width="100" align="right"><template #default="{ row }">{{ fixed(row.amount_per_unit, 2) }}</template></el-table-column>
            <el-table-column label="% к цене пая" width="100" align="right"><template #default="{ row }">{{ pct(row.pct_of_price) }}</template></el-table-column>
            <el-table-column label="Паёв, млн" width="90" align="right"><template #default="{ row }">{{ num(row.units_mln, 4) }}</template></el-table-column>
            <el-table-column label="Сумма, млн руб." width="110" align="right"><template #default="{ row }">{{ mln(row.amount_mln, 1) }}</template></el-table-column>
            <el-table-column prop="status" label="Статус" width="120" />
            <el-table-column label="Источник" width="130">
              <template #default="{ row }">
                <a v-if="row.source_url" :href="row.source_url" target="_blank" rel="noopener noreferrer">{{ row.source || 'открыть' }} ↗</a>
                <span v-else>{{ row.source || '' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="Комментарий" min-width="220"><template #default="{ row }"><span class="note">{{ row.comment }}</span></template></el-table-column>
          </el-table>
          <p class="note">Сумма в рублях – оценка: выплата на пай × число паёв на дату фиксации.</p>
        </el-tab-pane>

        <el-tab-pane :label="`Документы и ссылки (${f.documents.length + (d.links?.length || 0)})`" name="docs">
          <section>
            <div class="row-between">
              <h4>Документы</h4>
              <el-upload
                v-if="isOperator && !f.deleted_at"
                :show-file-list="false"
                :http-request="uploadDoc"
                accept=".pdf,.docx,.doc,.xlsx,.pptx,.png,.jpg,.jpeg,.txt,.md,.html,.htm"
                multiple
              >
                <el-button size="small" :loading="uploading"><el-icon><Upload /></el-icon>&nbsp;Прикрепить файл</el-button>
              </el-upload>
            </div>
            <el-table :data="f.documents" size="small" border empty-text="Документов нет: КИД, правила, презентацию можно прикрепить файлом">
              <el-table-column label="Документ" min-width="240">
                <template #default="{ row }">
                  <el-link type="primary" @click="openDoc(row)"><el-icon><Document /></el-icon>&nbsp;{{ row.title }}</el-link>
                  <div class="note">{{ row.filename }}</div>
                </template>
              </el-table-column>
              <el-table-column label="Вид" width="170"><template #default="{ row }">{{ title('document_kinds', row.kind) }}</template></el-table-column>
              <el-table-column label="Размер" width="90" align="right"><template #default="{ row }">{{ fileSize(row.size) }}</template></el-table-column>
              <el-table-column label="Первоисточник" width="120">
                <template #default="{ row }"><el-link v-if="row.source_url" :href="row.source_url" target="_blank" rel="noopener noreferrer">открыть ↗</el-link></template>
              </el-table-column>
              <el-table-column label="Загружен" width="160"><template #default="{ row }">{{ formatDate(row.uploaded_at) }} · {{ row.uploaded_by }}</template></el-table-column>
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
                <a :href="l.url" :title="l.url" target="_blank" rel="noopener noreferrer">{{ linkText(l) }}</a>
              </li>
            </ul>
          </section>
        </el-tab-pane>

        <el-tab-pane label="Качество данных" name="quality">
          <dl class="quality">
            <dt>Ссылка на сайт УК</dt><dd>{{ title('uk_link_statuses', d.quality?.uk_link_status) }}</dd>
            <dt>Подтверждение</dt><dd class="text">{{ d.quality?.sources || '–' }}</dd>
            <dt>Пробелы</dt><dd class="text">{{ d.quality?.gaps || '–' }}</dd>
            <dt>Расхождения и особые случаи</dt><dd class="text">{{ d.quality?.discrepancies || '–' }}</dd>
            <dt>Комментарий</dt><dd class="text">{{ d.quality?.comment || '–' }}</dd>
          </dl>
          <div v-if="f.last_import" class="note">
            Последнее обновление – загрузка «{{ f.last_import.filename || f.last_import.source || f.last_import.id.slice(0, 8) }}»
            от {{ formatDateTime(f.last_import.created_at) }} ({{ f.last_import.created_by }}).
            <router-link :to="`/data/funds/imports/${f.last_import.id}`">Подробнее</router-link>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`История (${f.revision_count})`" name="history" lazy>
          <el-timeline v-loading="revLoading" class="timeline">
            <el-timeline-item v-for="r in revisions" :key="r.version" :timestamp="`${formatDateTime(r.changed_at)} · ${r.changed_by}`" placement="top">
              <div><b>Версия {{ r.version }}</b> – {{ REVISION_ACTIONS[r.action] || r.action }}<span v-if="r.import_id" class="muted"> (загрузка)</span></div>
              <el-table v-if="r.changes && Object.keys(r.changes).length" :data="changeRows(r)" size="small" border class="changes" max-height="360">
                <el-table-column prop="field" label="Поле" width="280" />
                <el-table-column label="Было" min-width="180"><template #default="{ row }"><span class="old">{{ row.old }}</span></template></el-table-column>
                <el-table-column label="Стало" min-width="180"><template #default="{ row }"><span class="new">{{ row.new }}</span></template></el-table-column>
              </el-table>
            </el-timeline-item>
          </el-timeline>
        </el-tab-pane>

        <el-tab-pane label="JSON" name="json" lazy>
          <p class="note">Карточка в формате загрузки pfm.funds.v1 – образец для своих файлов и скриптов.</p>
          <pre class="json">{{ JSON.stringify(d, null, 2) }}</pre>
        </el-tab-pane>
      </el-tabs>

      <el-card v-if="f.similar.length" shadow="never" class="similar">
        <template #header>
          <b>Похожие фонды</b> <span class="muted">– тот же класс и тип; ближе по выплатам, стилю, размеру и расходам</span>
        </template>
        <el-table :data="f.similar" size="small" class="clickable" @row-click="(r: FundListItem) => $router.push(PATHS.fund(r.id))">
          <el-table-column label="Фонд" min-width="240">
            <template #default="{ row }">
              <b>{{ row.name }}</b>
              <span class="muted"><span class="dot sm" :style="{ background: companyColor(row.management_company) }" />{{ row.management_company }}</span>
            </template>
          </el-table-column>
          <el-table-column label="СЧА, млн" width="100" align="right"><template #default="{ row }">{{ mln(row.nav_mln) }}</template></el-table-column>
          <el-table-column :label="`С выплатами, % (${sel?.title || periodCode})`" width="170" align="right">
            <template #default="{ row }"><b :class="signClass(row.period?.return_total_pct)">{{ pct(row.period?.return_total_pct) }}</b></template>
          </el-table-column>
          <el-table-column label="Приток, млн" width="104" align="right"><template #default="{ row }"><span :class="signClass(row.period?.flow_mln)">{{ smln(row.period?.flow_mln) }}</span></template></el-table-column>
          <el-table-column label="TER, %" width="80" align="right"><template #default="{ row }">{{ pct(row.ter_pct) }}</template></el-table-column>
          <el-table-column label="Выплаты" width="130"><template #default="{ row }">{{ title('payout_policies', row.payout_policy) }}</template></el-table-column>
          <el-table-column label="Стиль" width="150"><template #default="{ row }">{{ title('management_styles', row.management_style) }}</template></el-table-column>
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

import { api, type Card, type CardPeriod, type DocumentInfo, type FundDetail, type FundListItem, type PeriodInfo, type Revision } from '../api'
import {
  barEnd, blnTick, categoryAxis, classColor, companyColor, esc, INK, INK_2, legendBase, MUTED, quarterAxisLabel, SERIES, signColor, textStyle,
  tooltipBase, valueAxis,
} from '../charts'
import { compare, COMPARE_MAX, inCompare, toggleCompare } from '../compare'
import ChartCard from '@spm/platform/src/components/ChartCard.vue'
import EChart from '@spm/platform/src/components/EChart.vue'
import PeriodSelect from '../components/PeriodSelect.vue'
import { fileSize, fixed, formatDate, formatDateTime, mln, money, num, pct, signClass, smln } from '../format'
import { fieldLabel, REVISION_ACTIONS, show } from '../labels'
import { PATHS } from '../paths'
import { classNote, fundTypeShort, loadReference, paysOut, STATUS_TAG, title } from '../ref'

const route = useRoute()
const router = useRouter()
const platform = getPlatform()
const isOperator = platform.canWrite('funds')

const f = ref<FundDetail | null>(null)
const loading = ref(false)
const error = ref('')
const tab = ref((route.query.tab as string) || 'overview')
const revisions = ref<Revision[]>([])
const revLoading = ref(false)
const savingAnalyst = ref(false)
const uploading = ref(false)
const periodCode = ref<string | null>((route.query.period as string) || null)

const d = computed<Card>(() => f.value!.data)
const aform = reactive({ score: '' as string | null, comment: '' as string | null, tags: [] as string[] })

const ownPeriods = computed<PeriodInfo[]>(() =>
  (f.value?.periods ?? []).map((p) => ({
    code: p.code, kind: p.kind, count: 1, start: p.start ?? null, end: p.end ?? null, partial: !!p.partial,
    with_return: p.return_unit_pct != null || p.return_total_pct != null ? 1 : 0, with_flow: p.flow_mln != null ? 1 : 0, title: p.title,
  })),
)
const sel = computed<CardPeriod | null>(() => f.value?.periods.find((p) => p.code === periodCode.value) ?? null)

/** Return with payouts as the server derives it: given, or the unit return for a fund without payouts. */
function effTotal(p: { return_total_pct?: number | null; return_unit_pct?: number | null } | null | undefined): number | null {
  if (!p) return null
  if (p.return_total_pct != null) return p.return_total_pct
  return f.value?.payout_policy === 'none' ? p.return_unit_pct ?? null : null
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    await loadReference()
    f.value = await api.fund(route.params.id as string, periodCode.value)
    if (!periodCode.value) periodCode.value = f.value.peers.period
    aform.score = f.value.data.analyst?.score ?? ''
    aform.comment = f.value.data.analyst?.comment ?? ''
    aform.tags = [...(f.value.data.tags ?? [])]
    revisions.value = []
    if (tab.value === 'history') loadRevisions()
  } catch (e: any) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function loadRevisions() {
  if (!f.value) return
  revLoading.value = true
  try {
    revisions.value = await api.revisions(f.value.id)
  } finally {
    revLoading.value = false
  }
}

watch(() => route.params.id, (id) => id && load(), { immediate: true })
watch(tab, (t) => {
  router.replace({ query: { ...route.query, tab: t } })
  if (t === 'history' && !revisions.value.length) loadRevisions()
})
// a link or Back/Forward to the same card with another tab or period
watch(() => route.query.tab, (t) => {
  if (typeof t === 'string' && t && t !== tab.value) tab.value = t
})
watch(() => route.query.period, (p) => {
  if (typeof p === 'string' && p && p !== periodCode.value) {
    periodCode.value = p
    load()
  }
})

/** Link text: its title, or a short form of a bare URL (host and last path segment). */
function linkText(l: { url: string; title?: string | null }): string {
  if (l.title && l.title !== l.url) return l.title
  try {
    const u = new URL(l.url)
    const parts = u.pathname.split('/').filter(Boolean)
    if (!parts.length) return u.hostname
    return parts.length === 1 ? `${u.hostname}/${parts[0]}` : `${u.hostname}/…/${parts[parts.length - 1]}`
  } catch {
    return l.url
  }
}

function setPeriod(code: string) {
  periodCode.value = code
  router.replace({ query: { ...route.query, period: code } })
  load()
}

// ---------------- peers
const peerRows = computed(() => {
  const p = f.value!.peers
  const s = sel.value
  const rank = (r: number | null, of: number) => (r ? `${r} из ${of}` : '–')
  return [
    { label: 'Доходность с выплатами, %', own: pct(effTotal(s)), median: pct(p.median_return_total_pct), rank: rank(p.rank_return, p.count_return) },
    { label: 'Приток, млн руб.', own: smln(s?.flow_mln), median: p.flow_mln == null ? '–' : `всего ${smln(p.flow_mln)}`, rank: rank(p.rank_flow, p.count_flow) },
    { label: 'СЧА, млн руб.', own: mln(f.value!.nav_mln), median: mln(p.median_nav_mln), rank: rank(p.rank_nav, p.count_nav) },
    { label: 'TER, % в год', own: pct(f.value!.ter_pct), median: pct(p.median_ter_pct), rank: rank(p.rank_ter, p.count_ter) },
  ]
})

// ---------------- quarters
const quarters = computed(() => (f.value?.periods ?? []).filter((p) => p.kind === 'quarter'))
const quarterTitles = computed(() => quarters.value.map((q) => q.title))
const hasPayouts = computed(() => paysOut(f.value?.payout_policy))

const quarterTable = computed(() => ({
  columns: ['Квартал', 'Пай, %', 'С выплатами, %', 'Приток, млн руб.', 'СЧА на конец, млн руб.'],
  rows: quarters.value.map((q) => [q.title, fixed(q.return_unit_pct, 2), fixed(effTotal(q), 2), smln(q.flow_mln), mln(q.nav_end_mln)]),
}))

const quarterReturnOption = computed(() => {
  const qs = quarters.value
  const series: any[] = []
  if (hasPayouts.value) {
    series.push({
      name: 'Пай',
      type: 'bar',
      barMaxWidth: 18,
      itemStyle: { color: MUTED },
      data: qs.map((q) => ({ value: q.return_unit_pct ?? null, itemStyle: { borderRadius: barEnd(false, (q.return_unit_pct ?? 0) < 0) } })),
    })
  }
  series.push({
    name: hasPayouts.value ? 'С учётом выплат' : 'Доходность пая',
    type: 'bar',
    barMaxWidth: 18,
    itemStyle: { color: SERIES[0] },
    data: qs.map((q) => {
      const v = effTotal(q)
      return { value: v, itemStyle: { color: signColor(v), borderRadius: barEnd(false, (v ?? 0) < 0) } }
    }),
  })
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v: number | null) => (v == null ? '–' : pct(v)) },
    legend: hasPayouts.value ? { ...legendBase, data: series.map((s) => s.name) } : undefined,
    grid: { left: 8, right: 16, top: hasPayouts.value ? 32 : 12, bottom: 8, containLabel: true },
    xAxis: categoryAxis(quarterTitles.value, { axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
    series,
  }
})

const quarterFlowOption = computed(() => {
  const qs = quarters.value
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v: number | null) => (v == null ? '–' : `${smln(v)} млн руб.`) },
    grid: { left: 8, right: 16, top: 12, bottom: 8, containLabel: true },
    xAxis: categoryAxis(quarterTitles.value, { axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: (v: number) => num(v, 0) } }),
    series: [
      {
        name: 'Приток',
        type: 'bar',
        barMaxWidth: 26,
        data: qs.map((q) => ({ value: q.flow_mln ?? null, itemStyle: { color: signColor(q.flow_mln), borderRadius: barEnd(false, (q.flow_mln ?? 0) < 0) } })),
      },
    ],
  }
})

const quarterNavOption = computed(() => {
  const qs = quarters.value
  return {
    textStyle,
    tooltip: { ...tooltipBase, trigger: 'axis', valueFormatter: (v: number | null) => (v == null ? '–' : money(v)) },
    grid: { left: 8, right: 16, top: 12, bottom: 8, containLabel: true },
    xAxis: categoryAxis(quarterTitles.value, { axisLabel: quarterAxisLabel }),
    yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: blnTick } }),
    series: [
      {
        name: 'СЧА',
        type: 'bar',
        barMaxWidth: 26,
        itemStyle: { color: classColor(f.value?.asset_class), borderRadius: barEnd(false) },
        data: qs.map((q) => q.nav_end_mln ?? null),
      },
    ],
  }
})

// ---------------- payouts
const distributions = computed(() =>
  Object.entries(d.value?.distributions ?? {})
    .map(([key, v]) => ({ key, date: key.split('#')[0], ...v }))
    .sort((a, b) => (a.key < b.key ? 1 : -1)),
)
const distributionsAsc = computed(() => [...distributions.value].reverse())

const distributionOption = computed(() => ({
  textStyle,
  tooltip: {
    ...tooltipBase,
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    formatter: (items: any[]) => {
      const x = distributionsAsc.value[items[0]?.dataIndex ?? 0]
      return `<b>${formatDate(x.date)}</b>${x.period ? ` · ${esc(x.period)}` : ''}<br/>на пай: <b>${fixed(x.amount_per_unit, 2)} руб.</b> (${pct(x.pct_of_price)})<br/>сумма: ${mln(x.amount_mln, 1)} млн руб.`
    },
  },
  grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
  xAxis: categoryAxis(distributionsAsc.value.map((x) => formatDate(x.date)), { axisLabel: { color: INK_2, fontSize: 10, rotate: 30 } }),
  yAxis: valueAxis({ axisLabel: { color: INK_2, fontSize: 11, formatter: '{value}%' } }),
  series: [
    {
      type: 'bar',
      barMaxWidth: 22,
      itemStyle: { color: SERIES[0], borderRadius: barEnd(false) },
      label: { show: distributionsAsc.value.length <= 12, position: 'top', color: INK, fontSize: 10, formatter: (p: any) => pct(p.value, 2) },
      data: distributionsAsc.value.map((x) => x.pct_of_price ?? null),
    },
  ],
}))

const distributionTable = computed(() => ({
  columns: ['Дата фиксации', 'За период', 'На пай, руб.', '% к цене пая', 'Сумма, млн руб.'],
  rows: distributions.value.map((x) => [formatDate(x.date), x.period ?? '', fixed(x.amount_per_unit, 2), fixed(x.pct_of_price, 2), mln(x.amount_mln, 1)]),
}))

// ---------------- history, analyst notes, documents
function changeRows(r: Revision) {
  return Object.entries(r.changes ?? {}).map(([k, v]) => ({ field: fieldLabel(k), old: show(v.old), new: show(v.new) }))
}

function back() {
  if (window.history.length > 1) router.back()
  else router.push(PATHS.catalog)
}

function toggle() {
  if (!toggleCompare(f.value!.id)) ElMessage.warning(`Сравнить можно не более ${COMPARE_MAX} фондов`)
}

async function saveAnalyst() {
  savingAnalyst.value = true
  try {
    f.value = await api.editAnalyst(f.value!.id, { score: aform.score || null, comment: aform.comment || null, tags: aform.tags })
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
    await api.uploadDocument(f.value!.id, form)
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
  await ElMessageBox.confirm('Фонд пропадёт из каталога и обзора рынка. Восстановить можно из карточки по прямой ссылке.', 'Удалить фонд?', {
    type: 'warning',
    confirmButtonText: 'Удалить',
  })
  try {
    await api.deleteFund(f.value!.id)
    ElMessage.success('Фонд удалён')
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function restore() {
  try {
    await api.restoreFund(f.value!.id)
    ElMessage.success('Фонд восстановлен')
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

function downloadJson() {
  const blob = new Blob([JSON.stringify({ format: 'pfm.funds.v1', mode: 'upsert', funds: [d.value] }, null, 2)], { type: 'application/json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${f.value!.key.replace(/[^\wА-Яа-яЁё.-]+/g, '_')}.json`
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
  flex-wrap: wrap;
}
.company {
  font-weight: 600;
  color: #191919;
  text-decoration: none;
}
.company:hover {
  text-decoration: underline;
}
.ids {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  color: #555;
  font-size: 13px;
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
.dot.sm {
  width: 7px;
  height: 7px;
}
.period-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}
.facts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  gap: 10px;
  margin: 12px 0 16px;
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
  font-size: 17px;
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
.charts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
  gap: 12px;
  margin: 8px 0 16px;
}
section {
  margin-bottom: 18px;
}
section h4 {
  margin: 10px 0 8px;
  font-size: 14px;
  color: #1f4e79;
}
dl {
  display: grid;
  grid-template-columns: 190px 1fr;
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
  font-size: 13px;
}
.note {
  font-size: 12px;
  color: #777;
  margin-top: 2px;
  line-height: 1.4;
}
.note.warn {
  color: var(--el-color-warning-dark-2);
}
.neg {
  color: #c62828;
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
  overflow-wrap: anywhere;
}
.quality {
  grid-template-columns: 240px 1fr;
  margin: 8px 0 16px;
}
.pay-chart {
  margin: 8px 0 12px;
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
.json {
  background: #f7f8fa;
  border-radius: 6px;
  padding: 12px;
  font-size: 12px;
  max-height: 600px;
  overflow: auto;
}
.similar {
  margin-top: 16px;
}
.clickable :deep(tr) {
  cursor: pointer;
}
</style>
