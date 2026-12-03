"""Інформаційно-пошукові запити (звіти).

Кожен запит описаний декларативно: параметри форми, SQL і колонки результату.
На сторінці звіту показується і сам SQL-запит – це зручно для пояснювальної записки.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from .crud import Column
from .db import query


@dataclass
class Param:
    name: str
    label: str
    type: str = "text" # text | date | time | number | select
    default: object = ""
    options: list | None = None # [(value, label)]
    options_sql: str | None = None


@dataclass
class Report:
    key: str
    title: str
    description: str
    sql: str
    columns: list[Column]
    params: list[Param] = field(default_factory=list)
    roles: tuple = ("admin",)
    chart: tuple | None = None # (колонка-підпис, колонка-значення)
    total: str | None = None # колонка, яку підсумувати


def _d(days=0):
    return lambda: (date.today() + timedelta(days=days)).isoformat()


DATE_FROM = Param("date_from", "З дати", "date", _d(-30))
DATE_TO = Param("date_to", "По дату", "date", _d(0))

REPORTS = [
    Report(
        "dishes", "Пошук страв у меню",
        "Пошук за назвою, категорією та діапазоном ціни.",
        """SELECT d.name, c.name AS category, d.price, d.portion_size || ' ' || d.portion_unit AS portion, d.is_available
FROM dishes d
JOIN menu_categories c ON c.category_id = d.category_id
WHERE d.name ILIKE '%%' || %(q)s || '%%'
  AND (%(category_id)s = '' OR d.category_id = NULLIF(%(category_id)s, '')::int)
  AND d.price BETWEEN COALESCE(NULLIF(%(price_min)s, '')::numeric, 0)
                  AND COALESCE(NULLIF(%(price_max)s, '')::numeric, 1e9)
ORDER BY c.sort_order, d.price""",
        [Column("name", "Страва"), Column("category", "Категорія"), Column("price", "Ціна", "money"),
         Column("portion", "Вихід"), Column("is_available", "Доступна", "badge:bool")],
        [Param("q", "Назва містить"),
         Param("category_id", "Категорія", "select",
               options_sql="SELECT category_id AS value, name AS label FROM menu_categories ORDER BY sort_order"),
         Param("price_min", "Ціна від", "number"), Param("price_max", "Ціна до", "number")],
        roles=("admin", "waiter", "cook", "barista"),
    ),
    Report(
        "free_tables", "Вільні столики на заданий час",
        "Столики з достатньою кількістю місць, які не заброньовані на вказаний проміжок.",
        """SELECT table_number, seats, location
FROM fn_free_tables(
       (%(date)s::date + %(time_from)s::time)::timestamptz,
       -- якщо «до» не пізніше за «з», кінець проміжку – наступного дня
       (%(date)s::date + %(time_to)s::time
          + CASE WHEN %(time_to)s::time <= %(time_from)s::time
                 THEN interval '1 day' ELSE interval '0' END)::timestamptz,
       %(guests)s::int)""",
        [Column("table_number", "Столик №"), Column("seats", "Місць"), Column("location", "Розташування")],
        [Param("date", "Дата", "date", _d(0)), Param("time_from", "З", "time", "18:00"),
         Param("time_to", "До", "time", "20:00"), Param("guests", "Гостей", "number", "2")],
        roles=("admin", "waiter"),
    ),
    Report(
        "reservations", "Бронювання за період / телефоном",
        "Пошук бронювань за датою та телефоном або ім'ям гостя.",
        """SELECT r.reserved_from, r.reserved_to, t.table_number, r.guest_name, r.guest_phone,
       r.guests_count, r.status
FROM reservations r
JOIN cafe_tables t ON t.table_id = r.table_id
WHERE r.reserved_from::date BETWEEN %(date_from)s AND %(date_to)s
  AND (r.guest_phone LIKE '%%' || %(q)s || '%%' OR r.guest_name ILIKE '%%' || %(q)s || '%%')
ORDER BY r.reserved_from""",
        [Column("reserved_from", "Початок", "dt"), Column("reserved_to", "Кінець", "dt"),
         Column("table_number", "Столик"), Column("guest_name", "Гість"), Column("guest_phone", "Телефон"),
         Column("guests_count", "Гостей"), Column("status", "Статус", "badge:reservation")],
        [Param("date_from", "З дати", "date", _d(-14)), Param("date_to", "По дату", "date", _d(14)),
         Param("q", "Телефон або ім'я")],
        roles=("admin", "waiter"),
    ),
    Report(
        "revenue", "Виторг за період",
        "Виторг, кількість чеків, середній чек і розподіл готівка/картка з групуванням по днях, тижнях або місяцях.",
        """SELECT date_trunc(%(grp)s, p.paid_at)::date AS period,
       COUNT(*) AS checks,
       SUM(p.amount) AS revenue,
       SUM(p.amount) FILTER (WHERE p.method = 'cash') AS cash,
       SUM(p.amount) FILTER (WHERE p.method = 'card') AS card,
       ROUND(AVG(p.amount), 2) AS avg_check
FROM payments p
WHERE p.paid_at::date BETWEEN %(date_from)s AND %(date_to)s
GROUP BY 1
ORDER BY 1""",
        [Column("period", "Період", "dt"), Column("checks", "Чеків"), Column("revenue", "Виторг", "money"),
         Column("cash", "Готівка", "money"), Column("card", "Картка", "money"), Column("avg_check", "Сер. чек", "money")],
        [DATE_FROM, DATE_TO,
         Param("grp", "Групувати", "select", "day", options=[("day", "по днях"), ("week", "по тижнях"), ("month", "по місяцях")])],
        chart=("period", "revenue"), total="revenue",
    ),
    Report(
        "top_dishes", "Найпопулярніші страви",
        "Топ-N страв за кількістю продажів у оплачених замовленнях за період.",
        """SELECT d.name, c.name AS category,
       SUM(oi.quantity) AS sold,
       SUM(oi.quantity * oi.unit_price) AS revenue,
       ROUND(100.0 * SUM(oi.quantity) / SUM(SUM(oi.quantity)) OVER (), 1) AS share_pct
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id AND o.status = 'paid'
JOIN dishes d ON d.dish_id = oi.dish_id
JOIN menu_categories c ON c.category_id = d.category_id
WHERE o.created_at::date BETWEEN %(date_from)s AND %(date_to)s
GROUP BY d.dish_id, d.name, c.name
ORDER BY sold DESC
LIMIT %(limit)s::int""",
        [Column("name", "Страва"), Column("category", "Категорія"), Column("sold", "Продано, шт"),
         Column("revenue", "Виторг", "money"), Column("share_pct", "Частка, %")],
        [DATE_FROM, DATE_TO, Param("limit", "Кількість", "number", "10")],
        chart=("name", "sold"),
    ),
    Report(
        "waiters", "Результати офіціантів",
        "Кількість обслужених замовлень, гостей, виторг і середній чек кожного офіціанта.",
        """SELECT e.last_name || ' ' || e.first_name AS waiter,
       COUNT(DISTINCT o.order_id) AS orders,
       SUM(o.guests_count) AS guests,
       SUM(p.amount) AS revenue,
       ROUND(AVG(p.amount), 2) AS avg_check
FROM orders o
JOIN payments p ON p.order_id = o.order_id
JOIN employees e ON e.employee_id = o.waiter_id
WHERE p.paid_at::date BETWEEN %(date_from)s AND %(date_to)s
GROUP BY e.employee_id, e.last_name, e.first_name
ORDER BY revenue DESC""",
        [Column("waiter", "Офіціант"), Column("orders", "Замовлень"), Column("guests", "Гостей"),
         Column("revenue", "Виторг", "money"), Column("avg_check", "Сер. чек", "money")],
        [DATE_FROM, DATE_TO],
        chart=("waiter", "revenue"), total="revenue",
    ),
    Report(
        "low_stock", "Що треба дозамовити",
        "Інгредієнти, залишок яких нижчий за мінімальний, з орієнтовною вартістю дозакупівлі.",
        """SELECT name, unit, stock_quantity, min_stock, shortage, price,
       ROUND(shortage * price, 2) AS est_cost
FROM low_stock_ingredients
ORDER BY shortage * price DESC""",
        [Column("name", "Інгредієнт"), Column("unit", "Од."), Column("stock_quantity", "Залишок", "num"),
         Column("min_stock", "Мінімум", "num"), Column("shortage", "Бракує", "num"),
         Column("price", "Ціна", "money"), Column("est_cost", "Вартість", "money")],
        roles=("admin", "cook", "barista"), total="est_cost",
    ),
    Report(
        "writeoffs", "Списання інгредієнтів за період",
        "Скільки кожного інгредієнта списано за причинами і на яку суму.",
        """SELECT i.name AS ingredient, i.unit, w.reason,
       COUNT(*) AS operations,
       SUM(w.quantity) AS quantity,
       ROUND(SUM(w.quantity) * i.price, 2) AS cost
FROM ingredient_writeoffs w
JOIN ingredients i ON i.ingredient_id = w.ingredient_id
WHERE w.created_at::date BETWEEN %(date_from)s AND %(date_to)s
  AND (%(reason)s = '' OR w.reason = %(reason)s)
GROUP BY i.ingredient_id, i.name, i.unit, i.price, w.reason
ORDER BY cost DESC""",
        [Column("ingredient", "Інгредієнт"), Column("unit", "Од."), Column("reason", "Причина", "badge:reason"),
         Column("operations", "Операцій"), Column("quantity", "Кількість", "num"), Column("cost", "Вартість", "money")],
        [DATE_FROM, DATE_TO,
         Param("reason", "Причина", "select",
               options=[("order", "Замовлення"), ("spoilage", "Псування"), ("inventory", "Інвентаризація")])],
        roles=("admin", "cook", "barista"), total="cost",
    ),
    Report(
        "hourly_load", "Завантаженість кафе по годинах",
        "Середня кількість замовлень на день, гостей і середній чек для кожної години роботи.",
        """SELECT EXTRACT(HOUR FROM o.created_at)::int AS hour,
       COUNT(*) AS orders,
       ROUND(COUNT(*)::numeric / GREATEST(%(date_to)s::date - %(date_from)s::date + 1, 1), 1) AS per_day,
       ROUND(AVG(o.guests_count), 1) AS avg_guests,
       ROUND(AVG(p.amount), 2) AS avg_check
FROM orders o
JOIN payments p ON p.order_id = o.order_id
WHERE o.created_at::date BETWEEN %(date_from)s AND %(date_to)s
GROUP BY 1
ORDER BY 1""",
        [Column("hour", "Година"), Column("orders", "Замовлень"), Column("per_day", "У середньому за день"),
         Column("avg_guests", "Сер. гостей"), Column("avg_check", "Сер. чек", "money")],
        [DATE_FROM, DATE_TO],
        chart=("hour", "per_day"),
    ),
]

BY_KEY = {r.key: r for r in REPORTS}
bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.route("/")
@login_required
def index():
    available = [r for r in REPORTS if current_user.role in r.roles]
    return render_template("reports_index.html", reports=available)


@bp.route("/<key>")
@login_required
def run(key):
    report = BY_KEY.get(key) or abort(404)
    if current_user.role not in report.roles:
        abort(403)
    values, options = {}, {}
    for p in report.params:
        default = p.default() if callable(p.default) else p.default
        values[p.name] = request.args.get(p.name, default)
        if p.type == "select":
            options[p.name] = p.options or [(r["value"], r["label"]) for r in query(p.options_sql)]
    rows = query(report.sql, values)
    total = sum((r[report.total] or 0) for r in rows) if report.total else None
    chart_max = max((r[report.chart[1]] or 0) for r in rows) if report.chart and rows else 0
    return render_template("report.html", report=report, rows=rows, values=values, options=options,
                           total=total, chart_max=chart_max)
