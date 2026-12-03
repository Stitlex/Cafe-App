-- ІС «Кафе» – фізична модель бази даних (PostgreSQL 16)
-- schema.sql : розширення та таблиці з обмеженнями цілісності

ALTER DATABASE cafe SET timezone TO 'Europe/Kyiv';
SET timezone TO 'Europe/Kyiv';

CREATE EXTENSION IF NOT EXISTS pgcrypto; -- хешування паролів (bcrypt)
CREATE EXTENSION IF NOT EXISTS btree_gist; -- EXCLUDE-обмеження для бронювань і змін

-- ПЕРСОНАЛ

-- Посади
CREATE TABLE positions (
    position_id serial CONSTRAINT pos_pk PRIMARY KEY,
    name varchar(50) NOT NULL CONSTRAINT pos_name_unq UNIQUE
);

-- Працівники
CREATE TABLE employees (
    employee_id serial CONSTRAINT emp_pk PRIMARY KEY,
    last_name varchar(50) NOT NULL,
    first_name varchar(50) NOT NULL,
    middle_name varchar(50),
    phone varchar(20) NOT NULL CONSTRAINT emp_phone_unq UNIQUE CONSTRAINT emp_phone_chk CHECK (phone ~ '^\+?[0-9 ()-]{10,20}$'),
    email varchar(100) CONSTRAINT emp_email_unq UNIQUE CONSTRAINT emp_email_chk CHECK (email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    hire_date date NOT NULL DEFAULT current_date,
    position_id integer NOT NULL CONSTRAINT emp_pos_fk REFERENCES positions (position_id),
    is_active boolean NOT NULL DEFAULT true
);

-- Облікові записи користувачів системи (1:1 з працівником)
CREATE TABLE users (
    user_id serial CONSTRAINT usr_pk PRIMARY KEY,
    employee_id integer NOT NULL CONSTRAINT usr_emp_unq UNIQUE CONSTRAINT usr_emp_fk REFERENCES employees (employee_id) ON DELETE CASCADE,
    username varchar(50) NOT NULL CONSTRAINT usr_username_unq UNIQUE CONSTRAINT usr_username_chk CHECK (username ~ '^[a-z0-9_.]{3,50}$'),
    password_hash varchar(255) NOT NULL,
    role varchar(10) NOT NULL CONSTRAINT usr_role_chk CHECK (role IN ('admin', 'waiter', 'cook', 'barista')),
    is_active boolean NOT NULL DEFAULT true,
    last_login timestamptz
);

-- Робочі зміни: кожен запис – робочий час одного працівника в певний день (1:N)
CREATE TABLE shifts (
    shift_id serial CONSTRAINT shf_pk PRIMARY KEY,
    employee_id integer NOT NULL CONSTRAINT shf_emp_fk REFERENCES employees (employee_id) ON DELETE CASCADE,
    shift_date date NOT NULL,
    start_time time NOT NULL,
    end_time time NOT NULL,
    name varchar(30) NOT NULL,
    CONSTRAINT shf_time_chk CHECK (end_time > start_time),
    CONSTRAINT shf_no_overlap EXCLUDE USING gist (
        employee_id WITH =,
        tsrange(shift_date + start_time, shift_date + end_time) WITH &&)
);

-- МЕНЮ

-- Категорії меню
CREATE TABLE menu_categories (
    category_id serial CONSTRAINT cat_pk PRIMARY KEY,
    name varchar(50) NOT NULL CONSTRAINT cat_name_unq UNIQUE,
    description text,
    sort_order integer NOT NULL DEFAULT 0
);

-- Страви та напої
CREATE TABLE dishes (
    dish_id serial CONSTRAINT dsh_pk PRIMARY KEY,
    category_id integer NOT NULL CONSTRAINT dsh_cat_fk REFERENCES menu_categories (category_id),
    name varchar(100) NOT NULL CONSTRAINT dsh_name_unq UNIQUE,
    description text,
    price numeric(8,2) NOT NULL CONSTRAINT dsh_price_chk CHECK (price > 0),
    portion_size integer CONSTRAINT dsh_portion_chk CHECK (portion_size > 0), -- вихід порції
    portion_unit varchar(2) NOT NULL DEFAULT 'г' CONSTRAINT dsh_portion_unit_chk CHECK (portion_unit IN ('г', 'мл')),
    is_available boolean NOT NULL DEFAULT true
);

-- СКЛАД

-- Інгредієнти
CREATE TABLE ingredients (
    ingredient_id serial CONSTRAINT ing_pk PRIMARY KEY,
    name varchar(100) NOT NULL CONSTRAINT ing_name_unq UNIQUE,
    unit varchar(5) NOT NULL CONSTRAINT ing_unit_chk CHECK (unit IN ('кг', 'л', 'шт')),
    price numeric(10,2) NOT NULL DEFAULT 0 CONSTRAINT ing_price_chk CHECK (price >= 0),
    stock_quantity numeric(10,3) NOT NULL DEFAULT 0 CONSTRAINT ing_stock_chk CHECK (stock_quantity >= 0),
    min_stock numeric(10,3) NOT NULL DEFAULT 0 CONSTRAINT ing_min_chk CHECK (min_stock >= 0)
);

-- Рецептура: витрата інгредієнтів на 1 порцію страви (M:N)
CREATE TABLE dish_ingredients (
    dish_id integer NOT NULL CONSTRAINT din_dsh_fk REFERENCES dishes (dish_id) ON DELETE CASCADE,
    ingredient_id integer NOT NULL CONSTRAINT din_ing_fk REFERENCES ingredients (ingredient_id),
    quantity numeric(10,3) NOT NULL CONSTRAINT din_qty_chk CHECK (quantity > 0),
    CONSTRAINT din_pk PRIMARY KEY (dish_id, ingredient_id)
);

-- ЗАЛ І ЗАМОВЛЕННЯ

-- Столики
CREATE TABLE cafe_tables (
    table_id serial CONSTRAINT tbl_pk PRIMARY KEY,
    table_number integer NOT NULL CONSTRAINT tbl_number_unq UNIQUE CONSTRAINT tbl_number_chk CHECK (table_number > 0),
    seats integer NOT NULL CONSTRAINT tbl_seats_chk CHECK (seats BETWEEN 1 AND 20),
    location varchar(10) NOT NULL CONSTRAINT tbl_location_chk CHECK (location IN ('зала', 'тераса', 'VIP')),
    is_active boolean NOT NULL DEFAULT true
);

-- Бронювання столиків
CREATE TABLE reservations (
    reservation_id serial CONSTRAINT rsv_pk PRIMARY KEY,
    table_id integer NOT NULL CONSTRAINT rsv_tbl_fk REFERENCES cafe_tables (table_id),
    guest_name varchar(100) NOT NULL,
    guest_phone varchar(20) NOT NULL CONSTRAINT rsv_phone_chk CHECK (guest_phone ~ '^\+?[0-9 ()-]{10,20}$'),
    guests_count integer NOT NULL CONSTRAINT rsv_guests_chk CHECK (guests_count > 0),
    reserved_from timestamptz NOT NULL,
    reserved_to timestamptz NOT NULL,
    status varchar(10) NOT NULL DEFAULT 'active'CONSTRAINT rsv_status_chk CHECK (status IN ('active', 'completed', 'cancelled')),
    created_by integer CONSTRAINT rsv_emp_fk REFERENCES employees (employee_id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT rsv_period_chk CHECK (reserved_to > reserved_from),
    CONSTRAINT rsv_no_overlap EXCLUDE USING gist (
        table_id WITH =,
        tstzrange(reserved_from, reserved_to) WITH &&
    ) WHERE (status = 'active')
);

-- Замовлення
CREATE TABLE orders (
    order_id serial CONSTRAINT ord_pk PRIMARY KEY,
    table_id integer CONSTRAINT ord_tbl_fk REFERENCES cafe_tables (table_id), -- NULL = «з собою»
    waiter_id integer NOT NULL CONSTRAINT ord_emp_fk REFERENCES employees (employee_id),
    status varchar(10) NOT NULL DEFAULT 'open' CONSTRAINT ord_status_chk CHECK (status IN ('open', 'paid', 'cancelled')),
    guests_count integer NOT NULL DEFAULT 1 CONSTRAINT ord_guests_chk CHECK (guests_count > 0),
    comment text,
    created_at timestamptz NOT NULL DEFAULT now(),
    closed_at timestamptz,
    CONSTRAINT ord_closed_chk CHECK (closed_at IS NULL OR closed_at >= created_at)
);

-- Позиції замовлення
CREATE TABLE order_items (
    order_item_id serial CONSTRAINT ori_pk PRIMARY KEY,
    order_id integer NOT NULL CONSTRAINT ori_ord_fk REFERENCES orders (order_id) ON DELETE CASCADE,
    dish_id integer NOT NULL CONSTRAINT ori_dsh_fk REFERENCES dishes (dish_id),
    quantity integer NOT NULL CONSTRAINT ori_qty_chk CHECK (quantity > 0),
    unit_price numeric(8,2) NOT NULL CONSTRAINT ori_price_chk CHECK (unit_price > 0),
    status varchar(10) NOT NULL DEFAULT 'waiting' CONSTRAINT ori_status_chk CHECK (status IN ('waiting', 'cooking', 'ready', 'served')),
    cook_id integer CONSTRAINT ori_cook_fk REFERENCES employees (employee_id), -- хто готував: кухар (страви) або бариста (напої)
    created_at timestamptz NOT NULL DEFAULT now(),
    comment varchar(200)
);

-- Журнал списання інгредієнтів
CREATE TABLE ingredient_writeoffs (
    writeoff_id serial CONSTRAINT wro_pk PRIMARY KEY,
    ingredient_id integer NOT NULL CONSTRAINT wro_ing_fk REFERENCES ingredients (ingredient_id),
    quantity numeric(10,3) NOT NULL CONSTRAINT wro_qty_chk CHECK (quantity > 0),
    reason varchar(10) NOT NULL CONSTRAINT wro_reason_chk CHECK (reason IN ('order', 'spoilage', 'inventory')),
    order_item_id integer CONSTRAINT wro_ori_fk REFERENCES order_items (order_item_id) ON DELETE SET NULL,
    employee_id integer CONSTRAINT wro_emp_fk REFERENCES employees (employee_id) ON DELETE SET NULL,
    comment text,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Оплати (одне замовлення – одна оплата)
CREATE TABLE payments (
    payment_id serial CONSTRAINT pay_pk PRIMARY KEY,
    order_id integer NOT NULL CONSTRAINT pay_ord_unq UNIQUE CONSTRAINT pay_ord_fk REFERENCES orders (order_id),
    amount numeric(10,2) NOT NULL CONSTRAINT pay_amount_chk CHECK (amount > 0),
    method varchar(5) NOT NULL CONSTRAINT pay_method_chk CHECK (method IN ('cash', 'card')),
    paid_at timestamptz NOT NULL DEFAULT now(),
    employee_id integer NOT NULL CONSTRAINT pay_emp_fk REFERENCES employees (employee_id)
);

COMMENT ON TABLE positions IS 'Посади працівників';
COMMENT ON TABLE employees IS 'Працівники кафе';
COMMENT ON TABLE users IS 'Облікові записи для входу в систему';
COMMENT ON TABLE shifts IS 'Робочі зміни працівників';
COMMENT ON TABLE menu_categories IS 'Категорії меню';
COMMENT ON TABLE dishes IS 'Страви та напої';
COMMENT ON TABLE dish_ingredients IS 'Рецептура страв';
COMMENT ON TABLE ingredients IS 'Інгредієнти на складі';
COMMENT ON TABLE ingredient_writeoffs IS 'Журнал списання інгредієнтів';
COMMENT ON TABLE cafe_tables IS 'Столики';
COMMENT ON TABLE reservations IS 'Бронювання столиків';
COMMENT ON TABLE orders IS 'Замовлення';
COMMENT ON TABLE order_items IS 'Позиції замовлень';
COMMENT ON TABLE payments IS 'Оплати замовлень';
