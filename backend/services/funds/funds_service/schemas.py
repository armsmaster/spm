"""Import format ``pfm.funds.v1`` – one standardized card per fund – and API output models.

Units: percent values are in percent (``14.23`` means 14.23%, not 0.1423); money is in million roubles
(fields ending in ``_mln``); fees are percent per year. Classifiers accept a code or a Russian title
(see ``reference.resolve``). Period figures are keyed by a period code (see ``periods``).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import periods as per
from . import reference as ref

FORMAT = "pfm.funds.v1"
MAX_FUNDS_PER_IMPORT = 5000
MAX_PERIODS = 300
MAX_DISTRIBUTIONS = 600
ISIN_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$")
DISTRIBUTION_KEY = re.compile(r"^(\d{4}-\d{2}-\d{2})(#\d{1,2})?$")

Pct = float  # percent value, e.g. 14.23


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _classifier(name: str, value: Any, *, required: bool = False) -> str | None:
    if value in (None, ""):
        if required:
            raise ValueError("обязательное поле")
        return None
    code = ref.resolve(name, str(value))
    if code is None:
        allowed = ", ".join(ref.CLASSIFIERS[name])
        raise ValueError(f"неизвестное значение «{value}»; допустимые коды: {allowed}")
    return code


def _http(v: str | None) -> str | None:
    if v is None:
        return v
    if not re.match(r"^https?://", v, re.I):
        raise ValueError("ссылка должна начинаться с http:// или https://")
    return v


class ClassificationIn(_Strict):
    asset_class: str = Field(description="Класс активов (объект инвестирования): money_market, bonds, equity, mixed …")
    specialization: str | None = Field(None, max_length=300, description="Специализация: «Все секторы», «Корпоративные» …")
    geography: str | None = Field(None, max_length=300, description="География вложений")
    strategy: str | None = Field(None, max_length=4000, description="Тип стратегии / философия: во что вкладывает, ориентир")
    management_style: str | None = Field(None, description="active – активное; passive – пассивное (индексное)")
    benchmark: str | None = Field(None, max_length=500, description="Ориентир (бенчмарк) по правилам или описанию УК")

    @field_validator("asset_class", mode="before")
    @classmethod
    def _ac(cls, v):
        return _classifier("asset_class", v, required=True)

    @field_validator("management_style", mode="before")
    @classmethod
    def _ms(cls, v):
        return _classifier("management_style", v)


class PayoutsIn(_Strict):
    policy: str | None = Field(None, description="none, monthly, quarterly, semiannual, annual, irregular, undisclosed")
    description: str | None = Field(None, max_length=1000, description="Как и когда выплачивается доход (текст)")
    source: str | None = Field(None, max_length=1000, description="Откуда данные о выплатах")

    @field_validator("policy", mode="before")
    @classmethod
    def _p(cls, v):
        return _classifier("payout_policy", v)


class FeesIn(_Strict):
    management_pct: Pct | None = Field(None, ge=0, le=100, description="Вознаграждение УК, % в год")
    infrastructure_pct: Pct | None = Field(None, ge=0, le=100, description="Спецдепозитарий, регистратор и др., % в год")
    other_pct: Pct | None = Field(None, ge=0, le=100, description="Прочие расходы, % в год")
    ter_pct: Pct | None = Field(None, ge=0, le=100, description="TER – суммарные расходы, % в год (по умолчанию сумма трёх)")
    entry_fee_text: str | None = Field(None, max_length=1000, description="Надбавки при выдаче паёв")
    exit_fee_text: str | None = Field(None, max_length=1000, description="Скидки при погашении паёв")
    note: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _ter(self) -> "FeesIn":
        parts = (self.management_pct, self.infrastructure_pct, self.other_pct)
        if self.ter_pct is None and all(p is not None for p in parts):
            self.ter_pct = round(sum(parts), 4)
        return self


class SnapshotIn(_Strict):
    as_of: date | None = Field(None, description="Дата среза: на какую дату СЧА и место")
    nav_mln: float | None = Field(None, ge=0, description="СЧА, млн руб.")
    nav_rank: int | None = Field(None, ge=1, description="Место по СЧА")
    nav_rank_universe: str | None = Field(None, max_length=300, description="Среди каких фондов место (рэнкинг)")
    unit_price: float | None = Field(None, gt=0, description="Расчётная стоимость пая, руб.")
    unit_holders: int | None = Field(None, ge=0, description="Число пайщиков")


class PeriodIn(_Strict):
    start: date | None = Field(None, description="Начало периода (дата рэнкинга)")
    end: date | None = Field(None, description="Конец периода")
    partial: bool | None = Field(None, description="Период ещё не закончился (с начала года / квартала)")
    from_first_price: bool | None = Field(None, description="С первой доступной оценки внутри периода")
    nav_start_mln: float | None = Field(None, ge=0, description="СЧА на начало, млн руб.")
    nav_end_mln: float | None = Field(None, ge=0, description="СЧА на конец, млн руб.")
    nav_change_mln: float | None = Field(None, description="Изменение СЧА за период, млн руб.")
    flow_mln: float | None = Field(None, description="Чистый приток (+) / отток (−), млн руб.")
    return_unit_pct: Pct | None = Field(None, ge=-100, description="Доходность пая, %")
    payouts_pct: Pct | None = Field(None, ge=0, description="Выплаты пайщикам, % к цене пая на начало периода")
    return_total_pct: Pct | None = Field(None, ge=-100, description="Доходность с учётом выплат, %")
    payouts_mln: float | None = Field(None, ge=0, description="Выплаты пайщикам, млн руб. (оценка)")
    profit_mln: float | None = Field(None, description="Прибыль фонда: ΔСЧА − приток + выплаты, млн руб.")
    source: str | None = Field(None, max_length=1000)
    note: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _dates(self) -> "PeriodIn":
        if self.start and self.end and self.end < self.start:
            raise ValueError("конец периода раньше начала")
        return self


class DistributionIn(_Strict):
    due_date: date | None = Field(None, description="Срок выплаты по источнику")
    record_unit_price: float | None = Field(None, ge=0, description="Стоимость пая на дату фиксации, руб.")
    record_nav_mln: float | None = Field(None, ge=0, description="СЧА на дату фиксации, млн руб.")
    period: str | None = Field(None, max_length=100, description="За какой период выплата: «3 кв. 2026»")
    amount_per_unit: float | None = Field(None, ge=0, description="Доход на 1 пай, руб.")
    pct_of_price: Pct | None = Field(None, ge=0, description="% к цене пая на начало периода")
    units_mln: float | None = Field(None, ge=0, description="Число паёв на дату фиксации, млн (оценка)")
    amount_mln: float | None = Field(None, ge=0, description="Сумма выплаты, млн руб. (оценка)")
    status: str | None = Field(None, max_length=100, description="Подтверждено / не подтверждено")
    source: str | None = Field(None, max_length=300)
    source_url: str | None = Field(None, max_length=2000)
    comment: str | None = Field(None, max_length=2000)

    @field_validator("source_url")
    @classmethod
    def _url(cls, v):
        return _http(v)


class LinkIn(_Strict):
    kind: str = "other"
    title: str | None = Field(None, max_length=300)
    url: str = Field(max_length=2000)

    @field_validator("kind", mode="before")
    @classmethod
    def _k(cls, v):
        return _classifier("link_kind", v or "other")

    @field_validator("url")
    @classmethod
    def _url(cls, v):
        return _http(v)


class TextsIn(_Strict):
    description: str | None = Field(None, max_length=6000, description="Кратко о фонде")
    key_risks: str | None = Field(None, max_length=4000)


class QualityIn(_Strict):
    uk_link_status: str | None = Field(None, description="Ссылка на сайт УК: confirmed | unconfirmed")
    sources: str | None = Field(None, max_length=6000, description="Чем подтверждены цифры")
    gaps: str | None = Field(None, max_length=6000, description="Чего нет")
    discrepancies: str | None = Field(None, max_length=6000, description="Расхождения и особые случаи")
    comment: str | None = Field(None, max_length=6000)

    @field_validator("uk_link_status", mode="before")
    @classmethod
    def _s(cls, v):
        return _classifier("uk_link_status", v)


class AnalystIn(_Strict):
    score: str | None = Field(None, max_length=100, description="Оценка аналитика")
    comment: str | None = Field(None, max_length=4000)


class FundIn(_Strict):
    key: str | None = Field(None, max_length=200, description="Уникальный ключ фонда; по умолчанию investfunds:<id>, "
                                                              "reg:<номер правил> или «УК|название»")
    name: str = Field(min_length=1, max_length=300, description="Название фонда")
    management_company: str = Field(min_length=1, max_length=200, description="Управляющая компания (краткое название)")
    management_company_full: str | None = Field(None, max_length=300, description="Полное наименование УК")
    fund_type: str = Field(description="open – ОПИФ, exchange – БПИФ, interval – ИПИФ, closed – ЗПИФ")
    status: str = Field("active", description="active, forming, terminating, terminated")
    investor_access: str = Field("undisclosed", description="retail | qualified | undisclosed")
    reg_number: str | None = Field(None, max_length=100, description="Регистрационный номер правил ДУ")
    investfunds_id: int | None = Field(None, ge=1, description="Номер фонда на investfunds.ru (из адреса /funds/<номер>/)")
    isin: str | None = None
    ticker: str | None = Field(None, max_length=20, description="Биржевой тикер (для БПИФ)")
    inception_date: date | None = Field(None, description="Дата завершения формирования")
    currency: str | None = Field(None, description="Валюта пая: RUB, USD, CNY …")
    min_investment: float | None = Field(None, ge=0, description="Минимальная сумма покупки, руб.")
    min_investment_text: str | None = Field(None, max_length=500)
    classification: ClassificationIn
    payouts: PayoutsIn = Field(default_factory=PayoutsIn)
    fees: FeesIn = Field(default_factory=FeesIn)
    snapshot: SnapshotIn = Field(default_factory=SnapshotIn)
    periods: dict[str, PeriodIn] = Field(
        default_factory=dict,
        description="Показатели по периодам: ключ – код периода (2024-Q1, 2025, 2026-11, 12M, 36M, SI)",
    )
    distributions: dict[str, DistributionIn] = Field(
        default_factory=dict, description="Выплаты дохода: ключ – дата фиксации реестра ГГГГ-ММ-ДД"
    )
    links: list[LinkIn] = Field(default_factory=list, max_length=50)
    texts: TextsIn = Field(default_factory=TextsIn)
    quality: QualityIn = Field(default_factory=QualityIn)
    analyst: AnalystIn = Field(default_factory=AnalystIn)
    tags: list[str] = Field(default_factory=list, max_length=30)
    extra: dict[str, Any] = Field(default_factory=dict, description="Произвольные дополнительные атрибуты")

    @field_validator("isin", mode="before")
    @classmethod
    def _isin(cls, v):
        if v in (None, ""):
            return None
        v = str(v).strip().upper()
        if not ISIN_PATTERN.match(v):
            raise ValueError("ISIN – 12 символов: 2 буквы страны, 9 букв/цифр, контрольная цифра")
        return v

    @field_validator("ticker")
    @classmethod
    def _ticker(cls, v):
        return v.upper() if v else None

    @field_validator("currency")
    @classmethod
    def _cur(cls, v):
        if v is None:
            return v
        v = v.upper()
        if not re.fullmatch(r"[A-Z]{3}", v):
            raise ValueError("код валюты из трёх латинских букв (RUB, USD …)")
        return v

    @field_validator("fund_type", mode="before")
    @classmethod
    def _ft(cls, v):
        return _classifier("fund_type", v, required=True)

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, v):
        return _classifier("status", v if v not in (None, "") else "active", required=True)

    @field_validator("investor_access", mode="before")
    @classmethod
    def _access(cls, v):
        return _classifier("investor_access", v if v not in (None, "") else "undisclosed", required=True)

    @field_validator("periods", mode="before")
    @classmethod
    def _period_keys(cls, v):
        if not isinstance(v, dict):
            return v
        if len(v) > MAX_PERIODS:
            raise ValueError(f"не больше {MAX_PERIODS} периодов")
        out: dict[str, Any] = {}
        for key, value in v.items():
            code = per.normalize(str(key))
            if code is None:
                raise ValueError(
                    f"неизвестный код периода «{key}»; примеры: 2024-Q1 (квартал), 2025 (год), 2026-11 (месяц), "
                    "12M (12 месяцев до даты среза), 36M, SI (с начала работы)"
                )
            if code in out:
                raise ValueError(f"период «{code}» указан дважды")
            out[code] = value
        return dict(sorted(out.items(), key=lambda kv: per.sort_key(kv[0])))

    @field_validator("distributions", mode="before")
    @classmethod
    def _dist_keys(cls, v):
        if not isinstance(v, dict):
            return v
        if len(v) > MAX_DISTRIBUTIONS:
            raise ValueError(f"не больше {MAX_DISTRIBUTIONS} выплат")
        for key in v:
            m = DISTRIBUTION_KEY.match(str(key))
            if not m:
                raise ValueError(f"ключ выплаты «{key}» – дата фиксации реестра ГГГГ-ММ-ДД (вторая выплата в тот же день – ГГГГ-ММ-ДД#2)")
            try:
                date.fromisoformat(m.group(1))
            except ValueError:
                raise ValueError(f"ключ выплаты «{key}»: нет такой даты") from None
        return dict(sorted(v.items()))

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return [t.strip()[:60] for t in v if t and t.strip()]

    @model_validator(mode="after")
    def _derive(self) -> "FundIn":
        if not self.key:
            if self.investfunds_id:
                self.key = f"investfunds:{self.investfunds_id}"
            elif self.reg_number:
                self.key = f"reg:{self.reg_number}"
            else:
                self.key = f"{self.management_company}|{self.name}"
        for code, p in self.periods.items():
            if p.partial is None:
                parsed = per.parse(code)
                p.partial = per.is_partial(parsed, p.end) if parsed else None
                if p.partial is False:
                    p.partial = None  # keep cards compact: only «true» is stored
        if self.payouts.policy is None and self.distributions:
            self.payouts.policy = "irregular"
        return self


class ImportIn(BaseModel):
    """Envelope of an upload. Items are validated one by one: an error in one fund does not reject the others."""
    model_config = ConfigDict(extra="forbid")

    format: Literal["pfm.funds.v1"] = FORMAT
    source: str | None = Field(None, max_length=300, description="Откуда данные: «Монитор ОПИФ 30.11.2026», «скрипт» …")
    as_of: date | None = Field(None, description="Дата среза данных")
    mode: Literal["upsert", "merge"] = Field(
        "upsert", description="upsert – карточка заменяется целиком; merge – обновляются только переданные поля"
    )
    funds: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_FUNDS_PER_IMPORT)


# ----------------------------------------------------------------- output models
class PeriodMetrics(BaseModel):
    code: str
    title: str
    start: date | None = None
    end: date | None = None
    partial: bool = False
    from_first_price: bool = False
    nav_start_mln: float | None = None
    nav_end_mln: float | None = None
    flow_mln: float | None = None
    return_unit_pct: float | None = None
    payouts_pct: float | None = None
    return_total_pct: float | None = None
    payouts_mln: float | None = None
    profit_mln: float | None = None


class FundListItem(BaseModel):
    id: uuid.UUID
    key: str
    name: str
    management_company: str
    fund_type: str
    status: str
    investor_access: str
    asset_class: str
    management_style: str | None
    specialization: str | None
    payout_policy: str
    isin: str | None
    ticker: str | None
    investfunds_id: int | None
    as_of: date | None
    nav_mln: float | None
    nav_rank: int | None
    management_fee_pct: float | None
    ter_pct: float | None
    uk_link_status: str | None
    tags: list[str]
    period: PeriodMetrics | None = None
    document_count: int = 0
    created_at: datetime
    updated_at: datetime


class FundPage(BaseModel):
    items: list[FundListItem]
    total: int
    period: str | None = None
    totals: dict[str, Any] | None = None


class ImportItemResult(BaseModel):
    removed_periods: list[str] = Field(default_factory=list)
    index: int
    key: str | None = None
    name: str | None = None
    action: str  # create | update | unchanged | error
    fund_id: uuid.UUID | None = None
    errors: list[dict[str, Any]] = Field(default_factory=list)
    changes: dict[str, Any] | None = None


class ImportPreview(BaseModel):
    total: int
    created: int
    updated: int
    unchanged: int
    errors: int
    items: list[ImportItemResult]


class ImportOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    created_by: str
    channel: str
    filename: str | None
    source: str | None
    as_of: date | None
    mode: str
    status: str
    task_run_id: uuid.UUID | None
    total: int
    created: int
    updated: int
    unchanged: int
    errors: int
    finished_at: datetime | None
    error: str | None
    items: list[ImportItemResult] | None = None


class ImportPage(BaseModel):
    items: list[ImportOut]
    total: int
