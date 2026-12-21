/** Russian labels of card fields (history diffs, comparison). */
import { DASH } from './format'

export const FIELD_LABELS: Record<string, string> = {
  key: 'Ключ',
  name: 'Название',
  management_company: 'Управляющая компания',
  management_company_full: 'УК – полное наименование',
  fund_type: 'Тип фонда',
  status: 'Статус фонда',
  investor_access: 'Для кого',
  reg_number: 'Номер правил ДУ',
  investfunds_id: 'Номер на investfunds',
  isin: 'ISIN',
  ticker: 'Тикер',
  inception_date: 'Дата формирования',
  currency: 'Валюта',
  min_investment: 'Минимальная сумма, руб.',
  min_investment_text: 'Минимальная сумма (текст)',
  'classification.asset_class': 'Класс активов',
  'classification.specialization': 'Специализация',
  'classification.geography': 'География',
  'classification.strategy': 'Тип стратегии / философия',
  'classification.management_style': 'Стиль управления',
  'classification.benchmark': 'Ориентир (бенчмарк)',
  'payouts.policy': 'Выплаты дохода',
  'payouts.description': 'Выплаты дохода (описание)',
  'payouts.source': 'Источник данных о выплатах',
  'fees.management_pct': 'Вознаграждение УК, % в год',
  'fees.infrastructure_pct': 'Инфраструктура, % в год',
  'fees.other_pct': 'Прочие расходы, % в год',
  'fees.ter_pct': 'TER, % в год',
  'fees.entry_fee_text': 'Надбавки при покупке',
  'fees.exit_fee_text': 'Скидки при погашении',
  'fees.note': 'Комиссии – примечание',
  'snapshot.as_of': 'Дата среза СЧА',
  'snapshot.nav_mln': 'СЧА, млн руб.',
  'snapshot.nav_rank': 'Место по СЧА',
  'snapshot.nav_rank_universe': 'Место по СЧА – среди каких фондов',
  'snapshot.unit_price': 'Цена пая, руб.',
  'snapshot.unit_holders': 'Число пайщиков',
  links: 'Ссылки',
  'texts.description': 'О фонде',
  'texts.key_risks': 'Ключевые риски',
  'quality.uk_link_status': 'Ссылка на УК: статус',
  'quality.sources': 'Подтверждение',
  'quality.gaps': 'Пробелы',
  'quality.discrepancies': 'Расхождения',
  'quality.comment': 'Комментарий к данным',
  'analyst.score': 'Оценка аналитика',
  'analyst.comment': 'Комментарий аналитика',
  tags: 'Метки',
}

export const PERIOD_FIELD_LABELS: Record<string, string> = {
  start: 'начало',
  end: 'конец',
  partial: 'период не закончен',
  nav_start_mln: 'СЧА на начало, млн руб.',
  nav_end_mln: 'СЧА на конец, млн руб.',
  flow_mln: 'приток / отток, млн руб.',
  return_unit_pct: 'доходность пая, %',
  payouts_pct: 'выплаты, % к цене пая',
  return_total_pct: 'доходность с учётом выплат, %',
  payouts_mln: 'выплаты, млн руб.',
  profit_mln: 'прибыль фонда, млн руб.',
  source: 'источник',
  note: 'примечание',
}

export const DISTRIBUTION_FIELD_LABELS: Record<string, string> = {
  period: 'за период',
  amount_per_unit: 'на пай, руб.',
  pct_of_price: '% к цене пая',
  units_mln: 'паёв, млн',
  amount_mln: 'сумма, млн руб.',
  status: 'статус',
  source: 'источник',
  source_url: 'ссылка на источник',
  comment: 'комментарий',
}

const QUARTER = /^(\d{4})-Q([1-4])$/
const TRAILING = /^(\d+)M$/

/** Short period name for labels: «3 кв. 2026», «2025 г.», «12 мес.», «с начала». */
export function periodName(code: string): string {
  const q = QUARTER.exec(code)
  if (q) return `${q[2]} кв. ${q[1]}`
  if (/^\d{4}$/.test(code)) return `${code} г.`
  const t = TRAILING.exec(code)
  if (t) {
    const m = Number(t[1])
    if (m % 12 === 0 && m >= 24) {
      const y = m / 12
      return `${y} ${y < 5 ? 'года' : 'лет'}`
    }
    return `${m} мес.`
  }
  if (code === 'SI') return 'с начала работы'
  return code
}

export function fieldLabel(path: string): string {
  if (FIELD_LABELS[path]) return FIELD_LABELS[path]
  const [head, code, field] = path.split('.')
  if (head === 'periods' && code) return `${periodName(code)}: ${PERIOD_FIELD_LABELS[field] ?? field ?? ''}`
  if (head === 'distributions' && code) {
    const [d, n] = code.split('#')
    const date = d.split('-').reverse().join('.')
    return `Выплата ${date}${n ? ` (№${n})` : ''}: ${DISTRIBUTION_FIELD_LABELS[field] ?? field ?? ''}`
  }
  if (head === 'extra') return `Доп. поле ${path.slice(6)}`
  return path
}

export const REVISION_ACTIONS: Record<string, string> = {
  create: 'Создана',
  update: 'Обновлена',
  edit: 'Заметки аналитика',
  delete: 'Удалена',
  restore: 'Восстановлена',
}

export function show(v: unknown): string {
  if (v === null || v === undefined || v === '') return DASH
  if (typeof v === 'boolean') return v ? 'да' : 'нет'
  if (typeof v === 'number') return v.toLocaleString('ru-RU', { maximumFractionDigits: 4 })
  if (Array.isArray(v)) return v.map((x) => (typeof x === 'object' && x ? (x as any).url ?? JSON.stringify(x) : String(x))).join(', ')
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
