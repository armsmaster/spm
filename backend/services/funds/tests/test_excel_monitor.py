import io
from datetime import date, datetime, timezone

import pytest
from openpyxl import Workbook, load_workbook

from funds_service import excel_monitor as em
from funds_service import periods as per
from funds_service.export_xlsx import funds_workbook
from funds_service.normalize import card_json, columns, period_rows
from funds_service.schemas import FundIn, ImportIn

MAIN_HEADERS = [
    "№", "Фонд", "Управляющая компания", "Класс активов", "Тип стратегии / философия (по правилам фонда и описанию УК)",
    "Специализация", "География", "Выплаты дохода пайщикам", "СЧА на 30.11.2026, млн руб.",
    "Место по СЧА среди открытых и биржевых ПИФ (рэнкинг investfunds)", "Вознаграждение УК, % в год",
    "Спецдепозитарий, регистратор и др., % в год", "Прочие расходы, % в год",
    "TER – суммарные расходы, % в год (максимум по ПДУ)",
    "2026 г.: доходность пая (30.12.2025–30.11.2026)", "2026 г.: выплаты пайщикам, % к цене пая на начало года",
    "2026 г.: доходность с учётом выплат", "2026 г.: приток / отток, млн руб.",
    "2026 г.: прибыль фонда, млн руб. (изменение СЧА − приток + выплаты)",
    "12 мес.: доходность пая (30.11.2025–30.11.2026)", "12 мес.: выплаты пайщикам, % к цене пая на начало",
    "12 мес.: доходность с учётом выплат", "12 мес.: приток / отток, млн руб.",
    "12 мес.: прибыль фонда, млн руб. (изменение СЧА − приток + выплаты)",
    "2024 г.: доходность пая", "2024 г.: доходность с учётом выплат", "2024 г.: приток / отток, млн руб.",
    "Страница фонда на сайте УК", "Ссылка на УК: статус", "Презентация / обзор", "Документы, КИД", "Investfunds",
    "Источник данных о выплатах", "Подтверждение", "Пробелы", "Комментарий",
]


def _monitor_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Монитор"
    ws.append(MAIN_HEADERS)
    ws.append([
        1, "Первая – Накопительный", "Первая", "Денежный",
        "Активная, денежный рынок: депозиты, флоатеры, репо. Ориентир – 70% RUONIA + 30% индекс флоатеров (RUFLCBTRAAA)",
        "Не определено", "Россия", "нет", 563530.86494671, 2, 0.01, 0.0008, 0.0025, 0.0133,
        0.1423, 0, 0.1423, 177329.41134238, 59510.23232534,
        0.158, 0, 0.158, 200562.20953223, 63788.9304523299,
        0.1409, 0.1409, 40045.81054438,
        "сайт УК", "подтверждено", "не найдено на сайте УК", "документы (КИД)", "investfunds",
        "–", "СЧА, притоки – подтверждено", "презентации на сайте УК не найдено", "–",
    ])
    ws.append([
        2, "БКС Капитал", "Брокеркредитсервис", "Облигации",
        "Пассивная, облигации: следует за индексом RUCBTRNS (корпоративные облигации)",
        "Все секторы", "Россия", "ежеквартально (фиксация в последний день квартала)", 1617.5, 80,
        0.012, 0.002, 0.003, 0.017,
        "нет данных", "нет данных", "нет данных", -120.5, "нет данных",
        -0.02, 0.1271, 0.1071, -300.25, 50.5,
        "нет данных", "нет данных", "–",
        "сайт УК", "не подтверждено полностью", "презентация", "нет", "investfunds",
        "investfunds – «Выплаты дохода»", "СЧА – подтверждено", "–", "Общая страница УК",
    ])
    ws.append([None, "Итого / среднее", None, None, None, None, None, None, 565148.36])
    links = {
        (2, 28): "https://first-am.ru/individuals/fund/pif-nakopitelniy",
        (2, 31): "https://first-am.ru/individuals/fund/pif-nakopitelniy/documents",
        (2, 32): "https://investfunds.ru/funds/4995/",
        (3, 28): "https://bcs.ru/am/pif",
        (3, 30): "https://bcs.ru/am/presentation.pdf",
        (3, 32): "https://investfunds.ru/funds/8710/",
    }
    for (r, c), url in links.items():
        ws.cell(row=r, column=c).hyperlink = url

    q = wb.create_sheet("Кварталы 2024–2026")
    q.append(["№", "Фонд", "Управляющая компания", "Класс активов", "Выплаты дохода пайщикам",
              "СЧА, 2 кв. 2026, млн руб.", "СЧА, 3 кв. 2026, млн руб.",
              "Приток / отток, 2 кв. 2026, млн руб.", "Приток / отток, 3 кв. 2026, млн руб.",
              "Доходность пая, 2 кв. 2026", "Доходность пая, 3 кв. 2026",
              "Доходность с учётом выплат, 2 кв. 2026", "Доходность с учётом выплат, 3 кв. 2026"])
    q.append([1, "Первая – Накопительный", "Первая", "Денежный", "нет", 481833.95, 520352.94, 70352.80, 22650.38,
              0.0363, 0.0329, 0.0363, 0.0329])
    q.append([2, "БКС Капитал", "Брокеркредитсервис", "Облигации", "ежеквартально", "–", 1700.1, "–", -50.0,
              "–", -0.01, "–", "нет данных"])
    q.append([None, "Итого", None, None, None, 481833.95])

    p = wb.create_sheet("Выплаты дохода")
    p.append(["Фонд", "Управляющая компания", "Квартал", "Дата фиксации реестра", "Доход на 1 пай, руб.",
              "% к цене пая на начало квартала", "Число паёв на дату фиксации, млн (оценка)",
              "Сумма выплаты, млн руб. (оценка)", "Источник", "Статус", "Комментарий"])
    p.append(["БКС Капитал", "Брокеркредитсервис", "3 кв. 2026", "30.09.2026", 18.31, 0.0390653344596555,
              3.66654537969895, 67.1344459022878, "investfunds", "подтверждено", "investfunds, таблица «Выплаты дохода»"])
    p.cell(row=2, column=9).hyperlink = "https://investfunds.ru/funds/8710/"
    p.append(["БКС Капитал", "Брокеркредитсервис", "1 кв. 2024", "нет данных", "нет данных", "нет данных",
              "нет данных", "нет данных", "investfunds", "не найдено", "нет в источниках"])
    p.append([])
    p.append(["Альфа-Капитал: доход начисляется ежедневно…"])
    p.append(["Фонд", "Показатель", "1 мес.", "3 мес.", "6 мес.", "1 год", "3 года", None, "Источник", "Статус"])
    p.append(["БКС Капитал", "Динамика пая", -0.0068, -0.0229, -0.0455, -0.0479, "Н/Д", None, "сайт УК", "подтверждено"])
    p.append(["БКС Капитал", "Общая доходность", 0.0027, 0.0158, 0.0301, 0.1032, "Н/Д", None, "сайт УК", "подтверждено"])
    p.cell(row=7, column=9).hyperlink = "https://bcs.ru/am/pif/dynamics"

    g = wb.create_sheet("Пробелы и расхождения")
    g.append(["Фонд", "Управляющая компания", "Что не так", "Комментарий"])
    g.append(["Первая – Накопительный", "Первая", "СЧА: нет данных за 1 кв. 2024", "–"])
    g.append(["Неизвестный фонд", "УК", "что-то", "–"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module")
def converted():
    return em.convert_workbook(_monitor_bytes(), "Монитор ОПИФ.xlsx")


def test_envelope(converted):
    env, warnings = converted
    ImportIn.model_validate(env)
    assert env["as_of"] == "2026-11-30"
    assert [f["key"] if "key" in f else f["investfunds_id"] for f in env["funds"]] == [4995, 8710]
    assert any("Тип фонда" in w for w in warnings)
    assert any("Неизвестный фонд" in w for w in warnings)


def test_money_market_fund(converted):
    env, _ = converted
    f = FundIn.model_validate(env["funds"][0])
    assert f.key == "investfunds:4995" and f.fund_type == "open"
    c = f.classification
    assert (c.asset_class, c.management_style) == ("money_market", "active")
    assert c.benchmark == "70% RUONIA + 30% индекс флоатеров (RUFLCBTRAAA)"
    assert f.payouts.policy == "none"
    assert (f.fees.management_pct, f.fees.infrastructure_pct, f.fees.other_pct, f.fees.ter_pct) == (1.0, 0.08, 0.25, 1.33)
    assert f.snapshot.nav_mln == 563530.8649 and f.snapshot.nav_rank == 2
    assert f.snapshot.nav_rank_universe == "среди открытых и биржевых ПИФ (рэнкинг investfunds)"
    y = f.periods["2026"]
    assert (str(y.start), str(y.end), y.partial) == ("2025-12-30", "2026-11-30", True)
    assert (y.return_unit_pct, y.payouts_pct, y.return_total_pct, y.flow_mln, y.profit_mln) == (14.23, 0.0, 14.23, 177329.4113, 59510.2323)
    assert y.nav_end_mln == 563530.8649  # ends on the snapshot date
    assert f.periods["12M"].return_total_pct == 15.8
    assert f.periods["2024"].nav_end_mln is None and f.periods["2024"].start is None
    assert f.periods["2026-Q3"].nav_end_mln == 520352.94 and f.periods["2026-Q3"].return_unit_pct == 3.29
    kinds = {link.kind: link for link in f.links}
    assert set(kinds) == {"uk_page", "kid", "investfunds"}
    assert kinds["kid"].title == "документы (КИД)" and kinds["uk_page"].title is None
    assert f.quality.uk_link_status == "confirmed"
    assert f.quality.gaps == "презентации на сайте УК не найдено"
    assert f.quality.discrepancies == "СЧА: нет данных за 1 кв. 2024"
    assert f.quality.comment is None


def test_fund_with_payouts(converted):
    env, _ = converted
    f = FundIn.model_validate(env["funds"][1])
    assert f.classification.management_style == "passive"
    assert f.classification.benchmark == "RUCBTRNS"
    assert f.payouts.policy == "quarterly"
    assert f.payouts.source == "investfunds – «Выплаты дохода»"
    y = f.periods["2026"]
    assert y.return_unit_pct is None and y.return_total_pct is None and y.flow_mln == -120.5
    m = f.periods["12M"]
    assert (m.return_unit_pct, m.payouts_pct, m.return_total_pct) == (-2.0, 12.71, 10.71)
    assert "2024" not in f.periods  # only placeholders in the row
    q3 = f.periods["2026-Q3"]
    assert (q3.nav_end_mln, q3.flow_mln, q3.return_unit_pct, q3.return_total_pct) == (1700.1, -50.0, -1.0, None)
    assert "2026-Q2" not in f.periods
    # official table of the management company fills trailing periods, never overwrites the main sheet
    assert f.periods["1M"].return_unit_pct == -0.68 and f.periods["1M"].return_total_pct == 0.27
    assert f.periods["12M"].return_total_pct == 10.71
    assert "36M" not in f.periods
    assert "https://bcs.ru/am/pif/dynamics" in f.periods["3M"].source
    assert list(f.distributions) == ["2026-09-30"]
    d = f.distributions["2026-09-30"]
    assert (d.period, d.amount_per_unit, d.pct_of_price, d.amount_mln) == ("3 кв. 2026", 18.31, 3.9065, 67.1344)
    assert d.source_url == "https://investfunds.ru/funds/8710/"
    kinds = {link.kind: link for link in f.links}
    assert kinds["presentation"].title == "презентация"
    assert f.quality.uk_link_status == "unconfirmed"
    # effective return with payouts is not invented for a payout fund
    rows = {r["code"]: r for r in period_rows(f)}
    assert rows["2026"]["return_total_pct"] is None


@pytest.mark.parametrize(
    "text, policy",
    [
        ("нет", "none"),
        ("ежеквартально (фиксация в последний день квартала)", "quarterly"),
        ("доход начисляется ежедневно, выплачивается ежеквартально", "quarterly"),
        ("ежеквартально; с 2027 г. – ежемесячно (в 2026 г. – доп. выплата за октябрь–ноябрь)", "quarterly"),
        ("ежемесячно", "monthly"),
        ("Без выплат", "none"),
        ("что-то ещё", "undisclosed"),
        (None, None),
    ],
)
def test_payout_policy(text, policy):
    assert em.payout_policy(text) == policy


def test_header_parsers():
    assert em.period_header("2026 г.: доходность пая (30.12.2025–30.11.2026)") == ("2026", "return_unit_pct", "2025-12-30", "2026-11-30")
    assert em.period_header("12 мес.: прибыль фонда, млн руб. (изменение СЧА − приток + выплаты)")[:2] == ("12M", "profit_mln")
    assert em.period_header("3 года: доходность с учётом выплат")[:2] == ("36M", "return_total_pct")
    assert em.period_header("1 мес.: источник данных")[:2] == ("1M", "source")
    assert em.period_header("ноябрь 2026: доходность пая")[:2] == ("2026-11", "return_unit_pct")
    assert em.period_header("с начала работы: доходность пая")[:2] == ("SI", "return_unit_pct")
    assert em.period_header("Комментарий") is None
    assert em.quarter_header("Доходность с учётом выплат, 1 кв. 2024") == ("2024-Q1", "return_total_pct")
    assert em.quarter_header("Приток / отток, 4 кв. 2026, млн руб.") == ("2026-Q4", "flow_mln")
    assert em.quarter_header("Класс активов") is None


def test_not_a_monitor():
    wb = Workbook()
    wb.active.append(["Группа", "Серия"])
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(ValueError, match="нет листа с фондами"):
        em.convert_workbook(buf.getvalue())
    with pytest.raises(ValueError, match="Не удалось прочитать"):
        em.convert_workbook(b"not excel")


def _available(cards: list[FundIn]) -> list[dict]:
    acc: dict[str, dict] = {}
    for c in cards:
        for r in period_rows(c):
            a = acc.setdefault(r["code"], {"code": r["code"], "kind": r["kind"], "count": 0, "start": None, "end": None,
                                           "partial": False})
            a["count"] += 1
            a["partial"] |= r["partial"]
            if r["start_date"] and (a["start"] is None or r["start_date"] < a["start"]):
                a["start"] = r["start_date"]
            if r["end_date"] and (a["end"] is None or r["end_date"] > a["end"]):
                a["end"] = r["end_date"]
    return sorted(acc.values(), key=lambda a: per.sort_key(a["code"]))


def _export_rows(env) -> tuple[list[dict], list[dict]]:
    cards = [FundIn.model_validate(f) for f in env["funds"]]
    now = datetime.now(timezone.utc)
    rows = [{**columns(c), "id": i, "created_at": now, "updated_at": now, "data": card_json(c)} for i, c in enumerate(cards)]
    return rows, _available(cards)


def test_export_round_trip(converted):
    """The default export (every period, period sources) converts back to exactly the same cards."""
    env, _ = converted
    rows, available = _export_rows(env)
    assert {"1M", "3M", "6M"} <= {a["code"] for a in available}  # from the official returns table
    content = funds_workbook(rows, available)

    wb = load_workbook(io.BytesIO(content))
    assert wb.sheetnames == ["Монитор", "Кварталы", "Выплаты дохода", "Как читать"]
    ws = wb["Монитор"]
    assert ws.cell(1, 1).font.name == "Aptos Narrow" and ws.cell(1, 1).fill.fgColor.rgb.endswith("D9D9D9")
    link_cells = [c for c in ws[2] if c.hyperlink]
    assert link_cells and all(c.font.underline == "single" for c in link_cells)
    headers = [c.value for c in ws[1]]
    assert "1 мес.: источник данных" in headers and "2026 г.: источник данных" not in headers
    readme = [c.value for c in wb["Как читать"]["A"]]
    assert "Важно" in readme and "Не загружать обратно" not in readme

    back, warnings = em.convert_workbook(content, "export.xlsx")
    assert not any("Тип фонда" in w for w in warnings)

    def norm(d):
        return card_json(FundIn.model_validate(d))

    assert len(back["funds"]) == len(env["funds"])
    for original, again in zip(env["funds"], back["funds"]):
        assert norm(again) == norm(original)


def test_export_with_fewer_periods_warns(converted):
    env, _ = converted
    rows, available = _export_rows(env)
    content = funds_workbook(rows, available, ["2026", "12M"])
    ws = load_workbook(io.BytesIO(content))["Как читать"]
    cells = {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(1, ws.max_row + 1)}
    note = cells["Не загружать обратно"]
    assert "1 мес." in note and "2024 г." in note and "2026 г." not in note


def test_formula_text_is_not_a_formula():
    card = FundIn.model_validate({
        "name": "=HYPERLINK(\"http://x\")", "management_company": "УК", "fund_type": "open",
        "classification": {"asset_class": "bonds"}, "snapshot": {"as_of": date(2026, 11, 30), "nav_mln": 1.0},
    })
    now = datetime.now(timezone.utc)
    content = funds_workbook([{**columns(card), "id": 1, "created_at": now, "updated_at": now, "data": card_json(card)}], [])
    ws = load_workbook(io.BytesIO(content))["Монитор"]
    assert ws.cell(2, 2).data_type == "s"


def test_payouts_after_empty_row_are_reported(converted):
    _, warnings = converted
    assert not any("таблица выплат закончилась" in w for w in warnings)  # the official table below is not payouts

    wb = load_workbook(io.BytesIO(_monitor_bytes()))
    ws = wb["Выплаты дохода"]
    ws.insert_rows(4)  # an empty row inside the payout list, the next payouts row moves below it
    ws.cell(5, 1).value, ws.cell(5, 2).value, ws.cell(5, 4).value, ws.cell(5, 5).value = (
        "БКС Капитал", "Брокеркредитсервис", "30.06.2026", 17.5)
    buf = io.BytesIO()
    wb.save(buf)
    env, warnings = em.convert_workbook(buf.getvalue())
    hit = [w for w in warnings if "таблица выплат закончилась" in w]
    assert len(hit) == 1 and "строки 5" in hit[0]
    bcs = next(f for f in env["funds"] if f["name"] == "БКС Капитал")
    assert list(bcs["distributions"]) == ["2026-09-30"]


def _convert(wb):
    stream = io.BytesIO()
    wb.save(stream)
    env, warnings = em.convert_workbook(stream.getvalue())
    return [FundIn.model_validate(c) for c in ImportIn.model_validate(env).funds], warnings


def _vertical_monitor():
    wb = Workbook()
    ws = wb.active
    ws.append(["Фонд", "Управляющая компания", "СЧА на 10.12.2026, млн руб.", "Тип фонда", "Класс активов",
               "Тикер", "Биржа: тикер, ISIN, подтверждение", "Investfunds", "Спецдепозитарий, % в год",
               "2026 г. · изменение цены пая", "2026 г. · доход на пай, % к цене на начало",
               "2026 г. · полная доходность", "2026 г.: приток / отток, млн руб.",
               "2026 г. · расчётная прибыль фонда, млн ₽", "12 мес. · полная доходность",
               "Доходность новых фондов с первой оценки до 10.12.2026", "Дата первой оценки новых фондов",
               "Неполные периоды: доходность с первой оценки пая", "Место по СЧА среди БПИФ на 30.11.2026",
               "Место по СЧА среди ОПИФ и БПИФ на 30.11.2026"])
    ws.append(["Фонд А", "УК", 100, "БПИФ", "Денежный", "LQDT", "Мосбиржа, тикер LQDT, ISIN RU000A1014L8.",
               "https://investfunds.ru/funds/5973/", 0.0000064, -0.02, 0.03, 0.01, -5, 6, 0.05,
               None, None, "–", 3, 7])
    ws.append(["Фонд Б", "УК", 25, "ОПИФ", "Акции", None, None, "https://investfunds.ru/funds/268/",
               0, 0.02, 0, 0.02, 25, 0, 0.01, 0.02, date(2026, 8, 3),
               "2026 г. – с 03.08.2026; 12 мес. – с 03.08.2026"])
    q = wb.create_sheet("История")
    q.append(["Фонд", "Управляющая компания", "Показатель", "3 кв. 2026", "4 кв. 2026"])
    for metric, value in [("СЧА на конец квартала, млн руб.", 95), ("Изменение СЧА за квартал, млн руб.", -1),
                          ("Приток / отток за квартал, млн руб.", 0), ("Доходность пая за квартал", -0.01),
                          ("Доходность с учётом выплат за квартал", 0.02)]:
        q.append(["Фонд А", "УК", metric, value, None])
    q.append(["Фонд Б", "УК", "Доходность пая за квартал", "неполный период", None])
    g = wb.create_sheet("Замечания")
    g.append(["Фонд", "Управляющая компания", "Что не так", "Комментарий"])
    g.append(["Все фонды", "–", "Общее", "Проверка"])
    g.append(["Выбыли у порога", None, "Отбор", "Проверка"])
    g.append(["Фонд А", "УК", "Сверка", "Замечание"])
    p = wb.create_sheet("Реестр")
    p.append(["Фонд", "Дата фиксации реестра", "Доход на 1 пай, руб.", "Срок выплаты по источнику",
              "Ссылка на источник сверки", "СЧА на отсечку, млн ₽", "Пай на отсечку, ₽"])
    p.append(["Фонд А", "30.11.2026", 1, "08.12.2026", "https://example.org/report", 90, 1.25])
    s = wb.create_sheet("Сверка")
    s.append(["Фонд", "Investfunds", "Пай 30.12.2025, ₽", "Пай 28.11.2025, ₽", "Пай 30.11.2026, ₽",
              "Пай 10.12.2026, ₽", "СЧА 30.12.2025, млн ₽", "СЧА 28.11.2025, млн ₽",
              "СЧА 30.11.2026, млн ₽", "СЧА 10.12.2026, млн ₽", "Выплаты за 2026, млн ₽ (оценка)"])
    s.append(["Фонд А", "https://investfunds.ru/funds/5973/", 1, 1, 1.05, 0.98, 100, 80, 90, 100, 1])
    return wb


def test_vertical_monitor_metrics_dates_and_identifiers():
    (a, b), warnings = _convert(_vertical_monitor())
    assert warnings == []
    assert (a.fund_type, a.ticker, a.isin, a.investfunds_id) == ("exchange", "LQDT", "RU000A1014L8", 5973)
    assert a.fees.infrastructure_pct == 0.00064
    assert a.snapshot.unit_price == 0.98 and a.snapshot.nav_rank == 7 and a.extra["exchange_nav_rank"] == 3
    y, m, q = (a.periods[k] for k in ("2026", "12M", "2026-Q3"))
    assert (y.return_unit_pct, y.payouts_pct, y.return_total_pct, y.flow_mln, y.profit_mln) == (-2, 3, 1, -5, 6)
    assert (y.start, y.end, y.partial, y.from_first_price, y.payouts_mln) == (date(2025, 12, 30), date(2026, 12, 10), True, False, 1)
    assert (m.start, m.end, m.nav_start_mln, m.nav_end_mln) == (date(2025, 11, 28), date(2026, 11, 30), 80, 90)
    assert (q.nav_end_mln, q.nav_change_mln, q.flow_mln, q.return_unit_pct, q.return_total_pct) == (95, -1, 0, -1, 2)
    assert "2026-Q4" not in a.periods and "2026-Q3" not in b.periods
    assert a.quality.discrepancies == "Сверка – Замечание"
    d = a.distributions["2026-11-30"]
    assert d.source_url == "https://example.org/report" and d.due_date == date(2026, 12, 8)
    assert (d.record_unit_price, d.record_nav_mln) == (1.25, 90)
    assert b.fund_type == "open" and b.periods["SI"].return_unit_pct == 2
    for code in ("2026", "12M"):
        p = b.periods[code]
        assert p.start == date(2026, 8, 3) and p.partial and p.from_first_price


def test_unsupported_metrics_and_missing_formula_results_warn():
    wb = _vertical_monitor()
    wb.active["K2"] = "=1/100"
    wb.active["J1"] = "2026 г. · новый показатель"
    wb.active["M2"] = "#REF!"
    wb["История"].append(["Фонд А", "УК", "Неизвестная величина", 10])
    wb["Замечания"].append(["Утраченный фонд", "УК", "Сверка", "Замечание"])
    _, warnings = _convert(wb)
    for expected in ("K2", "новый показатель", "M2", "неизвестная величина", "Утраченный фонд"):
        assert any(expected in message for message in warnings)


def test_same_name_funds_keep_separate_quarters_and_payouts_on_export(converted):
    env, _ = converted
    first, second = env["funds"]
    other = dict(second, name=first["name"], management_company=first["management_company"],
                 fund_type="exchange", ticker="EQMX", isin="RU000A101EJ5")
    rows, periods = _export_rows({"funds": [first, other]})
    out, warnings = em.convert_workbook(funds_workbook(rows, periods))
    assert warnings == []
    a, b = map(FundIn.model_validate, out["funds"])
    assert (a.fund_type, b.fund_type, b.ticker, b.isin) == ("open", "exchange", "EQMX", "RU000A101EJ5")
    assert a.periods["2026-Q3"].nav_end_mln == 520352.94 and b.periods["2026-Q3"].nav_end_mln == 1700.1
    assert not a.distributions and len(b.distributions) == 1
