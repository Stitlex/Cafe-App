"""Опис довідникових таблиць для універсального CRUD."""
from .crud import REGISTRY, Column, Crud, Field, bp

UNITS = [("кг", "кг"), ("л", "л"), ("шт", "шт")]
PORTION_UNITS = [("г", "г – вага (страви)"), ("мл", "мл – об'єм (напої)")]
LOCATIONS =[("зала", "Зала"), ("тераса", "Тераса"), ("VIP", "VIP")]

CRUDS = [
    Crud(
        name="categories", title="Категорії меню", title_one="Категорія",
        table="menu_categories", pk="category_id", icon="tags",
        fields=[
            Field("name", "Назва"),
            Field("description", "Опис", "textarea", required=False),
            Field("sort_order", "Порядок сортування", "number", min="0"),
        ],
        columns=[Column("sort_order", "№"), Column("name", "Назва"), Column("description", "Опис"),
                 Column("dishes_count", "Страв")],
        list_sql="""SELECT c.*, (SELECT COUNT(*) FROM dishes d WHERE d.category_id = c.category_id) AS dishes_count
                    FROM menu_categories c""",
        order_by="sort_order, name", search="name ILIKE %(like)s",
        roles_view=("admin",),
    ),
    Crud(
        name="dishes", title="Страви", title_one="Страва",
        table="dishes", pk="dish_id", icon="cup-hot", detail_endpoint="menu.dish_detail",
        fields=[
            Field("name", "Назва"),
            Field("category_id", "Категорія", "select",
                  options_sql="SELECT category_id AS value, name AS label FROM menu_categories ORDER BY sort_order"),
            Field("price", "Ціна, ₴", "number", step="0.01", min="0.01"),
            Field("portion_size", "Вихід порції", "number", required=False, min="1"),
            Field("portion_unit", "Одиниця виходу", "select", options=PORTION_UNITS,
                  help="Для страв – вага в грамах, для напоїв – об'єм у мілілітрах"),
            Field("description", "Опис", "textarea", required=False),
            Field("is_available", "Доступна для замовлення", "checkbox", required=False),
        ],
        columns=[Column("name", "Назва"), Column("category", "Категорія"), Column("price", "Ціна", "money"),
                 Column("portion", "Вихід"), Column("is_available", "Доступна", "badge:bool")],
        list_sql="""SELECT d.*, c.name AS category, c.sort_order,
                           d.portion_size || ' ' || d.portion_unit AS portion
                    FROM dishes d JOIN menu_categories c ON c.category_id = d.category_id""",
        order_by="sort_order, name", search="name ILIKE %(like)s OR category ILIKE %(like)s",
        roles_view=("admin",),
    ),
    Crud(
        name="ingredients", title="Інгредієнти", title_one="Інгредієнт",
        table="ingredients", pk="ingredient_id", icon="basket",
        fields=[
            Field("name", "Назва"),
            Field("unit", "Одиниця виміру", "select", options=UNITS),
            Field("price", "Закупівельна ціна за одиницю, ₴", "number", step="0.01", min="0",
                  help="Використовується для розрахунку собівартості страв."),
            Field("min_stock", "Мінімальний залишок", "number", step="0.001", min="0",
                  help="Нижче цього значення інгредієнт потрапляє у список «треба дозамовити». "
                       "Залишок змінюється лише через надходження та списання."),
        ],
        columns=[Column("name", "Назва"), Column("unit", "Од."), Column("stock_quantity", "Залишок", "num"),
                 Column("min_stock", "Мінімум", "num"), Column("is_low", "Мало", "badge:low"),
                 Column("price", "Ціна за од.", "money")],
        list_sql="""SELECT i.*, i.stock_quantity < i.min_stock AS is_low
                    FROM ingredients i""",
        order_by="is_low DESC, name", search="name ILIKE %(like)s",
        roles_view=("admin", "cook", "barista"),
    ),
    Crud(
        name="tables", title="Столики", title_one="Столик",
        table="cafe_tables", pk="table_id", icon="grid-3x3",
        fields=[
            Field("table_number", "Номер столика", "number", min="1"),
            Field("seats", "Кількість місць", "number", min="1"),
            Field("location", "Розташування", "select", options=LOCATIONS),
            Field("is_active", "Активний", "checkbox", required=False),
        ],
        columns=[Column("table_number", "№"), Column("seats", "Місць"), Column("location", "Розташування"),
                 Column("is_active", "Активний", "badge:bool")],
        list_sql="SELECT * FROM cafe_tables",
        order_by="table_number",
        roles_view=("admin",),
    ),
    Crud(
        name="positions", title="Посади", title_one="Посада",
        table="positions", pk="position_id", icon="briefcase",
        fields=[
            Field("name", "Назва"),
        ],
        columns=[Column("name", "Назва"), Column("employees_count", "Працівників")],
        list_sql="""SELECT p.*, (SELECT COUNT(*) FROM employees e WHERE e.position_id = p.position_id AND e.is_active)
                           AS employees_count
                    FROM positions p""",
        order_by="name",
    ),
    Crud(
        name="employees", title="Працівники", title_one="Працівник",
        table="employees", pk="employee_id", icon="people",
        fields=[
            Field("last_name", "Прізвище"),
            Field("first_name", "Ім'я"),
            Field("middle_name", "По батькові", required=False),
            Field("phone", "Телефон", "tel", help="Формат: +380XXXXXXXXX"),
            Field("email", "Email", "email", required=False),
            Field("hire_date", "Дата прийому", "date"),
            Field("position_id", "Посада", "select",
                  options_sql="SELECT position_id AS value, name AS label FROM positions ORDER BY name"),
            Field("is_active", "Працює", "checkbox", required=False),
        ],
        columns=[Column("full_name", "ПІБ"), Column("position", "Посада"), Column("phone", "Телефон"),
                 Column("hire_date", "Прийнятий", "dt"), Column("username", "Логін"),
                 Column("is_active", "Працює", "badge:bool")],
        list_sql="""SELECT e.*, concat_ws(' ', e.last_name, e.first_name, e.middle_name) AS full_name,
                           p.name AS position, u.username
                    FROM employees e
                    JOIN positions p ON p.position_id = e.position_id
                    LEFT JOIN users u ON u.employee_id = e.employee_id""",
        order_by="is_active DESC, full_name", search="full_name ILIKE %(like)s OR phone ILIKE %(like)s",
    ),
]


def register(app):
    for c in CRUDS:
        REGISTRY[c.name] = c
    app.register_blueprint(bp)
