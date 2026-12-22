<template>
  <div v-loading="!reference.ref" class="method">
    <template v-if="reference.ref">
      <el-card shadow="never" class="block">
        <template #header><b>Как читать показатели</b></template>
        <dl>
          <template v-for="m in reference.ref.methodology" :key="m.term">
            <dt>{{ m.term }}</dt>
            <dd>{{ m.text }}</dd>
          </template>
        </dl>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header><b>Классы активов</b> <span class="muted">– по объекту инвестирования из правил фонда и рэнкингов</span></template>
        <dl>
          <template v-for="a in reference.ref.asset_classes.filter((x) => x.note)" :key="a.code">
            <dt><span class="dot" :style="{ background: classColor(a.code) }" />{{ a.title }}</dt>
            <dd>{{ a.note }}</dd>
          </template>
        </dl>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header><b>Периоды</b></template>
        <dl>
          <dt>Квартал</dt><dd>Код 2026-Q3 – «3 кв. 2026». Показатели – с последней даты рэнкинга прошлого квартала по последнюю дату квартала.</dd>
          <dt>Календарный год</dt><dd>Код 2025 – «2025 г.». Текущий год – с начала года до даты среза, в названии указано «по ДД.ММ.ГГГГ».</dd>
          <dt>Скользящий период</dt><dd>Коды 1M, 3M, 6M, 12M, 36M – периоды до даты наблюдения. Она может быть раньше даты среза СЧА.</dd>
          <dt>С первой оценки пая</dt><dd>Если история фонда начинается внутри периода, карточка показывает доходность с первой оценки. В среднюю доходность, медиану и рейтинг за весь период она не входит.</dd>
          <dt>С начала работы</dt><dd>Код SI – с даты формирования фонда.</dd>
        </dl>
        <p class="note">
          Период выбирается в поле «Период» над графиками и таблицами; по умолчанию – 12 месяцев. Обзор рынка и графики по
          кварталам считаются по нынешней выборке фондов: фонды, которые закрылись или не попали в выборку, в прошлых периодах
          не учтены.
        </p>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header><b>Откуда данные</b></template>
        <ul class="sources">
          <li>
            СЧА, притоки, доходность пая, комиссии – рэнкинги
            <a href="https://investfunds.ru/" target="_blank" rel="noopener noreferrer">investfunds.ru</a>; по каждому фонду – ссылка на его страницу.
          </li>
          <li>Выплаты дохода – таблица «Выплаты дохода» на странице фонда на investfunds и сообщения управляющих компаний.</li>
          <li>Описание стратегии, ориентир, документы – сайты управляющих компаний, правила доверительного управления, КИД.</li>
          <li>Что подтверждено, а что рассчитано или не найдено – во вкладке «Качество данных» карточки фонда.</li>
        </ul>
        <p class="note">
          Данные загружаются из мониторинга ОПИФ или БПИФ в Excel или из JSON в формате pfm.funds.v1 (раздел «Данные и API»). В истории загрузок сохраняется JSON, в том числе после преобразования Excel. У каждой карточки есть история изменений.
        </p>
      </el-card>

      <el-alert type="info" :closable="false" show-icon title="Материал не является инвестиционной рекомендацией">
        Доходность в прошлом не гарантирует доходности в будущем. Стоимость паёв может как расти, так и снижаться.
        Показатели рассчитаны по открытым данным и могут отличаться от отчётности управляющих компаний.
      </el-alert>
    </template>
  </div>
</template>

<script setup lang="ts">
import { classColor } from '../charts'
import { useReference } from '../ref'

const reference = useReference()
</script>

<style scoped>
.method {
  max-width: 1000px;
}
.block {
  margin-bottom: 16px;
}
dl {
  display: grid;
  grid-template-columns: 220px 1fr;
  gap: 10px 16px;
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
}
dt {
  font-weight: 600;
  color: #333;
}
dd {
  margin: 0;
  color: #444;
}
.dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-right: 8px;
}
.sources {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.6;
}
.note {
  font-size: 12px;
  color: #777;
  line-height: 1.5;
}
</style>
