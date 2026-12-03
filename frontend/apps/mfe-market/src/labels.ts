/** Russian labels of card fields (history diffs, terms table, comparison). */
export const TERM_LABELS: Record<string, string> = {
  coupon_pa: 'Купон, % годовых',
  guaranteed_coupon_pa: 'Гарантированный купон, % годовых',
  coupon_barrier_pct: 'Купонный барьер, % от начального',
  memory: 'Эффект памяти купона',
  autocall_barrier_pct: 'Барьер автоотзыва, %',
  knock_in_barrier_pct: 'Барьер защиты номинала, %',
  participation_pct: 'Коэффициент участия, %',
  cap_pct: 'Кэп (ограничение роста), %',
  strike_pct: 'Страйк, %',
  observation_frequency: 'Частота наблюдений',
  notes: 'Примечания к параметрам',
}

export const FIELD_LABELS: Record<string, string> = {
  key: 'Ключ',
  isin: 'ISIN',
  issuer_group: 'Группа',
  issuer: 'Эмитент',
  series: 'Серия',
  name: 'Название',
  status: 'Статус',
  'dates.placement': 'Начало размещения',
  'dates.maturity': 'Погашение',
  'dates.book_period': 'Сбор заявок',
  tenor_years: 'Срок, лет',
  'classification.product_type': 'Вид продукта',
  'classification.subtype': 'Подвид',
  'classification.mechanics': 'Механика',
  'underlying.asset_class': 'Класс базового актива',
  'underlying.description': 'Базовый актив (описание)',
  'underlying.items': 'Базовые активы',
  'protection.type': 'Защита капитала',
  'protection.level_pct': 'Уровень защиты / барьер',
  'protection.description': 'Защита (описание)',
  investor_access: 'Доступность',
  'income.description': 'Доход / купон',
  'income.target_yield_pa': 'Ориентир дохода, % год.',
  'income.target_yield_text': 'Ориентир дохода (текст)',
  'income.coupon_frequency': 'Периодичность выплат',
  'income.autocall': 'Автоколл',
  'income.autocall_description': 'Автоотзыв (описание)',
  'scenarios.moderate_pa': 'Умеренный сценарий, % год.',
  'scenarios.positive_pa': 'Позитивный сценарий, % год.',
  'scenarios.negative_pa': 'Негативный сценарий, % год.',
  'scenarios.stress_pa': 'Стресс-сценарий, % год.',
  'scenarios.method': 'Метод расчёта сценариев',
  risk_rating: 'Риск-рейтинг',
  'pricing.issue_price_pct': 'Цена размещения, %',
  'pricing.issue_price_text': 'Цена размещения (текст)',
  'pricing.nominal': 'Номинал',
  'pricing.nominal_text': 'Номинал (текст)',
  'pricing.min_investment': 'Минимальная сумма',
  'pricing.min_investment_text': 'Минимальная сумма (текст)',
  'pricing.currency': 'Валюта',
  'pricing.currency_text': 'Валюта (текст)',
  'volume.issue_amount': 'Объём выпуска',
  'volume.placed_amount': 'Размещено',
  'volume.placed_quantity': 'Размещено, шт.',
  legal_form: 'Юридическая форма',
  'texts.description': 'Краткое описание',
  'texts.investor_view': 'Ожидание инвестора',
  'texts.key_risks': 'Ключевые риски',
  'texts.costs': 'Издержки',
  'texts.early_exit': 'Досрочный выход',
  'texts.legal_form': 'Юридическая форма (текст)',
  links: 'Ссылки',
  'quality.sources': 'Подтверждение (страницы документов)',
  'quality.discrepancies': 'Расхождения',
  'quality.gaps': 'Пробелы',
  'analyst.score': 'Оценка аналитика',
  'analyst.comment': 'Комментарий аналитика',
  tags: 'Метки',
}

export function fieldLabel(path: string): string {
  if (FIELD_LABELS[path]) return FIELD_LABELS[path]
  if (path.startsWith('terms.')) return TERM_LABELS[path.slice(6)] ?? path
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
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'boolean') return v ? 'да' : 'нет'
  if (Array.isArray(v)) return v.map((x) => (typeof x === 'object' ? (x as any).code ?? (x as any).url ?? JSON.stringify(x) : String(x))).join(', ')
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
