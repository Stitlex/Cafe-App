"""Робота з базою даних PostgreSQL через psycopg 3 (без ORM).

Усі запити – звичайний SQL з параметрами (%s), що захищає від SQL-ін'єкцій.
"""
from contextlib import contextmanager

import psycopg
from psycopg import errors
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_pool: ConnectionPool | None = None


class DBError(Exception):
    """Помилка БД з повідомленням, зрозумілим користувачу."""


# Тексти помилок для обмежень цілісності (за назвою CONSTRAINT)
CONSTRAINT_MESSAGES = {
    "rsv_no_overlap": "Цей столик уже заброньовано на вибраний час",
    "rsv_period_chk": "Час закінчення бронювання має бути пізніше за час початку",
    "rsv_phone_chk": "Невірний формат телефону",
    "emp_phone_chk": "Невірний формат телефону",
    "emp_phone_unq": "Працівник з таким телефоном уже існує",
    "emp_email_unq": "Працівник з таким email уже існує",
    "emp_email_chk": "Невірний формат email",
    "usr_username_unq": "Такий логін уже зайнятий",
    "usr_username_chk": "Логін: 3–50 символів, лише малі латинські літери, цифри, «_» та «.»",
    "usr_emp_unq": "У цього працівника вже є обліковий запис",
    "shf_time_chk": "Кінець зміни має бути пізніше за початок",
    "shf_no_overlap": "У цього працівника вже є зміна, що перетинається з цим часом",
    "dsh_name_unq": "Страва з такою назвою вже існує",
    "dsh_price_chk": "Ціна має бути більшою за 0",
    "cat_name_unq": "Категорія з такою назвою вже існує",
    "ing_name_unq": "Інгредієнт з такою назвою вже існує",
    "ing_stock_chk": "Залишок на складі не може бути від'ємним",
    "din_pk": "Цей інгредієнт уже є в рецептурі",
    "spi_pk": "Інгредієнт повторюється в поставці",
    "tbl_number_unq": "Столик з таким номером уже існує",
    "pos_name_unq": "Посада з такою назвою вже існує",
    "pay_ord_unq": "Замовлення вже оплачене",
}


def init_pool(dsn: str) -> None:
    global _pool
    _pool = ConnectionPool(dsn, min_size=1, max_size=5, kwargs={"row_factory": dict_row}, open=True)


def _friendly(e: psycopg.Error) -> str:
    diag = getattr(e, "diag", None)
    constraint = diag.constraint_name if diag else None
    if constraint and constraint in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[constraint]
    if isinstance(e, errors.RaiseException): # RAISE EXCEPTION з тригера
        return diag.message_primary
    if isinstance(e, errors.ForeignKeyViolation):
        return "Неможливо виконати: запис пов'язаний з іншими даними"
    if isinstance(e, errors.UniqueViolation):
        return "Такий запис уже існує"
    if isinstance(e, errors.CheckViolation):
        return f"Невірне значення (обмеження {constraint})"
    if isinstance(e, errors.NotNullViolation):
        return f"Поле «{diag.column_name}» обов'язкове"
    if isinstance(e, errors.InsufficientPrivilege):
        return "Недостатньо прав у базі даних для цієї операції"
    if isinstance(e, (errors.InvalidTextRepresentation, errors.InvalidDatetimeFormat,
                      errors.NumericValueOutOfRange, errors.DatetimeFieldOverflow)):
        return "Невірний формат введених даних"
    if isinstance(e, errors.DataException):
        return "Невірні дані: перевірте введені дати, час і числа"
    return f"Помилка бази даних: {diag.message_primary if diag else e}"


@contextmanager
def transaction():
    """Транзакція: усі запити всередині блоку або виконуються разом, або відкочуються."""
    try:
        with _pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    yield cur
    except psycopg.Error as e:
        raise DBError(_friendly(e)) from e


def query(sql: str, params=None) -> list[dict]:
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def query_one(sql: str, params=None) -> dict | None:
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(sql: str, params=None) -> dict | None:
    """INSERT/UPDATE/DELETE. Повертає рядок, якщо в запиті є RETURNING."""
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.fetchone() if cur.description else None
