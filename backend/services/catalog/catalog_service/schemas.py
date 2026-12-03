"""Import format ``spm.products.v1`` — one standardized card per issue — and API output models.

Percent values are given in percent: ``13.7`` means 13.7% (not 0.137).
Classifiers accept a code or a Russian title (see ``reference.resolve``).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import reference as ref

FORMAT = "spm.products.v1"
MAX_PRODUCTS_PER_IMPORT = 5000
ISIN_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$")

Pct = float  # percent value, e.g. 13.7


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


class UnderlyingIn(_Strict):
    code: str = Field(min_length=1, max_length=40, description="Тикер или код актива: SBER, IMOEX, USDRUB, CR:LKOH …")
    name: str | None = Field(None, max_length=300)
    kind: str | None = Field(None, description="Вид актива: equity, equity_foreign, etf, index, bond, bond_index, fx, rate, commodity, credit, other")
    isin: str | None = None
    weight_pct: Pct | None = None
    note: str | None = Field(None, max_length=500)

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        return v.upper()

    @field_validator("kind")
    @classmethod
    def _kind(cls, v):
        return _classifier("underlying_kind", v)


class DatesIn(_Strict):
    placement: date | None = Field(None, description="Начало размещения (для внебиржевых — дата паспорта)")
    maturity: date | None = Field(None, description="Плановое погашение / исполнение")
    book_period: str | None = Field(None, max_length=500, description="Сбор заявок (текст)")


class ClassificationIn(_Strict):
    product_type: str = Field(description="Вид продукта (классификация аналитика по формуле выплат)")
    subtype: str | None = Field(None, max_length=300)
    mechanics: str | None = Field(None, max_length=1000, description="Как конструкцию называет документ")

    @field_validator("product_type", mode="before")
    @classmethod
    def _pt(cls, v):
        return _classifier("product_type", v, required=True)


class UnderlyingBlockIn(_Strict):
    asset_class: str
    description: str | None = Field(None, max_length=4000)
    items: list[UnderlyingIn] = Field(default_factory=list, max_length=50)

    @field_validator("asset_class", mode="before")
    @classmethod
    def _ac(cls, v):
        return _classifier("asset_class", v, required=True)


class ProtectionIn(_Strict):
    type: str = Field(description="full | partial | conditional | none | undisclosed")
    level_pct: Pct | None = Field(None, description="100 — полная; минимум выплаты для частичной; барьер для условной")
    description: str | None = Field(None, max_length=1000)

    @field_validator("type", mode="before")
    @classmethod
    def _t(cls, v):
        return _classifier("protection_type", v, required=True)


class IncomeIn(_Strict):
    description: str | None = Field(None, max_length=4000, description="Доход / купон (текст)")
    target_yield_pa: Pct | None = Field(None, description="Заявленный ориентир дохода, % годовых (максимальный)")
    target_yield_text: str | None = Field(None, max_length=2000)
    coupon_frequency: str | None = Field(None, max_length=100, description="Периодичность выплат: ежемесячно, ежеквартально, в конце срока …")
    autocall: bool | None = None
    autocall_description: str | None = Field(None, max_length=2000)


class TermsIn(_Strict):
    """Numeric payoff parameters — what is needed to price the product."""
    coupon_pa: Pct | None = None
    guaranteed_coupon_pa: Pct | None = None
    coupon_barrier_pct: Pct | None = None
    memory: bool | None = None
    autocall_barrier_pct: Pct | None = None
    knock_in_barrier_pct: Pct | None = Field(None, description="Барьер защиты номинала (предельное значение)")
    participation_pct: Pct | None = None
    cap_pct: Pct | None = None
    strike_pct: Pct | None = None
    observation_frequency: str | None = Field(None, max_length=100)
    notes: str | None = Field(None, max_length=2000)


class ScenariosIn(_Strict):
    moderate_pa: Pct | None = Field(None, description="Умеренный сценарий паспорта, % годовых (метод эмитента)")
    positive_pa: Pct | None = None
    negative_pa: Pct | None = None
    stress_pa: Pct | None = None
    method: str | None = Field(None, description="simple — простой процент; compound — сложный")
    horizon_years: float | None = Field(None, ge=0, le=50, description="Горизонт сценариев, лет (по умолчанию — срок продукта)")

    @field_validator("method", mode="before")
    @classmethod
    def _m(cls, v):
        return _classifier("yield_method", v)


class PricingIn(_Strict):
    issue_price_pct: Pct | None = Field(None, description="Цена размещения, % номинала")
    issue_price_text: str | None = Field(None, max_length=500)
    nominal: float | None = Field(None, ge=0)
    nominal_text: str | None = Field(None, max_length=500)
    min_investment: float | None = Field(None, ge=0, description="Минимальная сумма в валюте продукта")
    min_investment_text: str | None = Field(None, max_length=500)
    currency: str | None = Field(None, description="Валюта продукта: RUB, USD, CNY …")
    currency_text: str | None = Field(None, max_length=300)

    @field_validator("currency")
    @classmethod
    def _cur(cls, v):
        if v is None:
            return v
        v = v.upper()
        if not re.fullmatch(r"[A-Z]{3}", v):
            raise ValueError("код валюты из трёх латинских букв (RUB, USD …)")
        return v


class VolumeIn(_Strict):
    issue_amount: float | None = Field(None, ge=0, description="Объём выпуска, в валюте продукта")
    placed_amount: float | None = Field(None, ge=0, description="Размещено, в валюте продукта")
    placed_quantity: int | None = Field(None, ge=0)
    note: str | None = Field(None, max_length=500)


class TextsIn(_Strict):
    description: str | None = Field(None, max_length=6000, description="Краткое описание: что это, на что ставка, сколько и при каком условии")
    investor_view: str | None = Field(None, max_length=2000, description="Ожидание инвестора")
    key_risks: str | None = Field(None, max_length=4000)
    costs: str | None = Field(None, max_length=4000, description="Издержки")
    early_exit: str | None = Field(None, max_length=4000, description="Досрочный выход")
    legal_form: str | None = Field(None, max_length=1000, description="Юридическая форма (текст документа)")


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
    def _url(cls, v: str) -> str:
        if not re.match(r"^https?://", v, re.I):
            raise ValueError("ссылка должна начинаться с http:// или https://")
        return v


class QualityIn(_Strict):
    sources: str | None = Field(None, max_length=6000, description="Подтверждение: страницы документов для ключевых цифр")
    discrepancies: str | None = Field(None, max_length=6000)
    gaps: str | None = Field(None, max_length=6000)


class AnalystIn(_Strict):
    score: str | None = Field(None, max_length=100, description="Оценка К1–К5")
    comment: str | None = Field(None, max_length=4000)


class ProductIn(_Strict):
    key: str | None = Field(None, max_length=200, description="Уникальный ключ выпуска; по умолчанию ISIN или «группа|серия»")
    isin: str | None = None
    issuer_group: str = Field(min_length=1, max_length=60, description="Группа: Сбер, ВТБ, АТОН, БКС …")
    issuer: str | None = Field(None, max_length=300, description="Юрлицо-эмитент / контрагент")
    series: str = Field(min_length=1, max_length=300, description="Серия выпуска или номер карточки продукта")
    name: str | None = Field(None, max_length=300, description="Маркетинговое название")
    status: str
    dates: DatesIn = Field(default_factory=DatesIn)
    tenor_years: float | None = Field(None, ge=0, le=50)
    classification: ClassificationIn
    underlying: UnderlyingBlockIn
    protection: ProtectionIn
    investor_access: str
    income: IncomeIn = Field(default_factory=IncomeIn)
    terms: TermsIn = Field(default_factory=TermsIn)
    scenarios: ScenariosIn = Field(default_factory=ScenariosIn)
    risk_rating: int | None = Field(None, ge=1, le=7, description="Риск-рейтинг паспорта, N из 7")
    pricing: PricingIn = Field(default_factory=PricingIn)
    volume: VolumeIn = Field(default_factory=VolumeIn)
    legal_form: str | None = Field(None, description="structured_bond | bond_structured_income | otc_contract | other")
    texts: TextsIn = Field(default_factory=TextsIn)
    links: list[LinkIn] = Field(default_factory=list, max_length=50)
    quality: QualityIn = Field(default_factory=QualityIn)
    analyst: AnalystIn = Field(default_factory=AnalystIn)
    tags: list[str] = Field(default_factory=list, max_length=30)
    extra: dict[str, Any] = Field(default_factory=dict, description="Произвольные дополнительные атрибуты")

    @field_validator("isin")
    @classmethod
    def _isin(cls, v):
        if v in (None, ""):
            return None
        v = v.strip().upper()
        if not ISIN_PATTERN.match(v):
            raise ValueError("ISIN — 12 символов: 2 буквы страны, 9 букв/цифр, контрольная цифра")
        return v

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, v):
        return _classifier("status", v, required=True)

    @field_validator("investor_access", mode="before")
    @classmethod
    def _access(cls, v):
        return _classifier("investor_access", v, required=True)

    @field_validator("legal_form", mode="before")
    @classmethod
    def _lf(cls, v):
        return _classifier("legal_form", v)

    @model_validator(mode="after")
    def _derive(self) -> "ProductIn":
        if not self.key:
            self.key = self.isin or f"{self.issuer_group}|{self.series}"
        d = self.dates
        if self.tenor_years is None and d.placement and d.maturity and d.maturity > d.placement:
            self.tenor_years = round((d.maturity - d.placement).days / 365.25, 2)
        if d.placement and d.maturity and d.maturity < d.placement:
            raise ValueError("дата погашения раньше даты размещения")
        return self


class ImportIn(BaseModel):
    """Envelope of an upload. Items are validated one by one: an error in one product does not reject the others."""
    model_config = ConfigDict(extra="forbid")

    format: Literal["spm.products.v1"] = FORMAT
    source: str | None = Field(None, max_length=300, description="Откуда данные: «Мониторинг 01.12.2026», «скрипт парсинга сайта» …")
    as_of: date | None = Field(None, description="Дата среза данных")
    mode: Literal["upsert", "merge"] = Field(
        "upsert", description="upsert — карточка заменяется целиком; merge — обновляются только переданные поля"
    )
    products: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_PRODUCTS_PER_IMPORT)


# ----------------------------------------------------------------- output models
class ProductListItem(BaseModel):
    id: uuid.UUID
    key: str
    isin: str | None
    issuer_group: str
    issuer: str | None
    series: str
    name: str | None
    status: str
    placement_date: date | None
    maturity_date: date | None
    tenor_years: float | None
    product_type: str
    subtype: str | None
    asset_class: str
    underlying_codes: list[str]
    protection_type: str
    protection_level: float | None
    investor_access: str
    currency: str | None
    legal_form: str | None
    risk_rating: int | None
    target_yield_pa: float | None
    moderate_pa: float | None
    moderate_compound_pa: float | None
    coupon_pa: float | None
    issue_price_pct: float | None
    autocall: bool | None
    issue_amount: float | None
    placed_amount: float | None
    tags: list[str]
    document_count: int = 0
    last_margin_pct: float | None = None
    last_margin_pa: float | None = None
    created_at: datetime
    updated_at: datetime


class ProductPage(BaseModel):
    items: list[ProductListItem]
    total: int


class ImportItemResult(BaseModel):
    index: int
    key: str | None = None
    series: str | None = None
    action: str  # create | update | unchanged | error
    product_id: uuid.UUID | None = None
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
