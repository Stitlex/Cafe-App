-- functions.sql : функції та тригери (бізнес-правила на рівні БД)

-- Сума замовлення
CREATE OR REPLACE FUNCTION fn_order_total(p_order_id integer)
RETURNS numeric(10,2) LANGUAGE sql STABLE AS $$
    SELECT COALESCE(SUM(quantity * unit_price), 0)::numeric(10,2)
    FROM order_items
    WHERE order_id = p_order_id;
$$;

-- Скільки порцій страви можна приготувати з поточних залишків
CREATE OR REPLACE FUNCTION fn_portions_available(p_dish_id integer)
RETURNS integer LANGUAGE sql STABLE AS $$
    SELECT MIN(FLOOR(i.stock_quantity / di.quantity))::integer
    FROM dish_ingredients di
    JOIN ingredients i ON i.ingredient_id = di.ingredient_id
    WHERE di.dish_id = p_dish_id;
$$;

-- Вільні столики на заданий проміжок часу для заданої кількості гостей
CREATE OR REPLACE FUNCTION fn_free_tables(p_from timestamptz, p_to timestamptz, p_guests integer)
RETURNS SETOF cafe_tables LANGUAGE sql STABLE AS $$
    SELECT t.*
    FROM cafe_tables t
    WHERE t.is_active
      AND t.seats >= p_guests
      AND NOT EXISTS (
            SELECT 1 FROM reservations r
            WHERE r.table_id = t.table_id
              AND r.status = 'active'
              AND tstzrange(r.reserved_from, r.reserved_to) && tstzrange(p_from, p_to))
    ORDER BY t.seats, t.table_number;
$$;


-- Тригер: списання інгредієнтів зі складу
-- Будь-який запис у журналі списань зменшує залишок.
-- Якщо інгредієнта недостатньо – помилка зі зрозумілим текстом.
CREATE OR REPLACE FUNCTION trg_writeoff_apply()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    stock_left numeric;
    item_name text;
    ingr_unit text;
BEGIN
    SELECT stock_quantity, name, unit INTO stock_left, item_name, ingr_unit
    FROM ingredients WHERE ingredient_id = NEW.ingredient_id
    FOR UPDATE;

    IF stock_left < NEW.quantity THEN
        RAISE EXCEPTION 'Недостатньо інгредієнта «%»: на складі % %, потрібно % %',
            item_name, round(stock_left, 3), ingr_unit, round(NEW.quantity, 3), ingr_unit
            USING ERRCODE = 'P0001';
    END IF;

    UPDATE ingredients
    SET stock_quantity = stock_quantity - NEW.quantity
    WHERE ingredient_id = NEW.ingredient_id;

    RETURN NEW;
END;
$$;

CREATE TRIGGER writeoff_apply
BEFORE INSERT ON ingredient_writeoffs
FOR EACH ROW EXECUTE FUNCTION trg_writeoff_apply();


-- Надходження на склад
-- Збільшує залишок інгредієнта і (за потреби) оновлює закупівельну ціну.
CREATE OR REPLACE FUNCTION fn_restock(p_ingredient_id integer, p_quantity numeric, p_price numeric DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF p_quantity IS NULL OR p_quantity <= 0 THEN
        RAISE EXCEPTION 'Кількість надходження має бути більшою за нуль';
    END IF;
    UPDATE ingredients
    SET stock_quantity = stock_quantity + p_quantity,
        price = COALESCE(p_price, price)
    WHERE ingredient_id = p_ingredient_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Інгредієнт не знайдено';
    END IF;
END;
$$;


-- Тригери позицій замовлення
-- INSERT: фіксуємо ціну з меню, перевіряємо, що замовлення відкрите і страва доступна
CREATE OR REPLACE FUNCTION trg_order_item_before_insert()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    order_status text;
    menu_price numeric;
    dish_available boolean;
    item_name text;
BEGIN
    SELECT status INTO order_status FROM orders WHERE order_id = NEW.order_id;
    IF order_status <> 'open' THEN
        RAISE EXCEPTION 'Замовлення №% закрите – додавати страви не можна', NEW.order_id;
    END IF;

    SELECT price, is_available, name INTO menu_price, dish_available, item_name
    FROM dishes WHERE dish_id = NEW.dish_id;
    IF NOT dish_available THEN
        RAISE EXCEPTION 'Страва «%» зараз недоступна', item_name;
    END IF;

    IF NEW.unit_price IS NULL THEN
        NEW.unit_price := menu_price;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_item_before_insert
BEFORE INSERT ON order_items
FOR EACH ROW EXECUTE FUNCTION trg_order_item_before_insert();

-- UPDATE: контроль переходів статусу; при переході waiting → cooking
-- інгредієнти списуються за рецептурою
CREATE OR REPLACE FUNCTION trg_order_item_before_update()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    order_status text;
    r record;
BEGIN
    SELECT status INTO order_status FROM orders WHERE order_id = NEW.order_id;

    IF order_status <> 'open'
       AND (NEW.dish_id <> OLD.dish_id OR NEW.quantity <> OLD.quantity OR NEW.unit_price <> OLD.unit_price) THEN
        RAISE EXCEPTION 'Замовлення №% закрите – змінювати позиції не можна', NEW.order_id;
    END IF;

    IF OLD.status <> 'waiting' AND (NEW.dish_id <> OLD.dish_id OR NEW.quantity <> OLD.quantity) THEN
        RAISE EXCEPTION 'Страва вже готується – змінити її не можна';
    END IF;

    IF NEW.status <> OLD.status THEN
        -- дозволені лише переходи вперед: waiting → cooking → ready → served
        IF array_position(ARRAY['waiting','cooking','ready','served'], NEW.status)
           <> array_position(ARRAY['waiting','cooking','ready','served'], OLD.status) + 1 THEN
            RAISE EXCEPTION 'Неможливий перехід статусу: % → %', OLD.status, NEW.status;
        END IF;

        IF NEW.status = 'cooking' THEN
            FOR r IN
                SELECT ingredient_id, quantity * NEW.quantity AS qty
                FROM dish_ingredients WHERE dish_id = NEW.dish_id
            LOOP
                INSERT INTO ingredient_writeoffs (ingredient_id, quantity, reason, order_item_id, employee_id)
                VALUES (r.ingredient_id, r.qty, 'order', NEW.order_item_id, NEW.cook_id);
            END LOOP;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER order_item_before_update
BEFORE UPDATE ON order_items
FOR EACH ROW EXECUTE FUNCTION trg_order_item_before_update();

-- DELETE: видаляти можна лише позиції, які ще не почали готувати
CREATE OR REPLACE FUNCTION trg_order_item_before_delete()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'waiting'
       AND EXISTS (SELECT 1 FROM orders WHERE order_id = OLD.order_id AND status = 'open') THEN
        RAISE EXCEPTION 'Страва вже готується – видалити її не можна';
    END IF;
    RETURN OLD;
END;
$$;

CREATE TRIGGER order_item_before_delete
BEFORE DELETE ON order_items
FOR EACH ROW EXECUTE FUNCTION trg_order_item_before_delete();


-- Тригери замовлення
-- Закрите (оплачене або скасоване) замовлення змінювати не можна
CREATE OR REPLACE FUNCTION trg_order_before_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'open' THEN
        RAISE EXCEPTION 'Замовлення №% вже закрите', OLD.order_id;
    END IF;
    IF NEW.status = 'cancelled' THEN
        IF EXISTS (SELECT 1 FROM order_items WHERE order_id = OLD.order_id AND status <> 'waiting') THEN
            RAISE EXCEPTION 'Не можна скасувати замовлення: частину страв уже приготовано';
        END IF;
        NEW.closed_at := COALESCE(NEW.closed_at, now());
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER order_before_update
BEFORE UPDATE ON orders
FOR EACH ROW EXECUTE FUNCTION trg_order_before_update();


-- Тригери оплати
-- Перед оплатою: замовлення відкрите, всі страви подані, сума збігається
CREATE OR REPLACE FUNCTION trg_payment_before_insert()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    order_status text;
    order_sum numeric;
BEGIN
    SELECT status INTO order_status FROM orders WHERE order_id = NEW.order_id FOR UPDATE;
    IF order_status <> 'open' THEN
        RAISE EXCEPTION 'Замовлення №% вже закрите', NEW.order_id;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM order_items WHERE order_id = NEW.order_id) THEN
        RAISE EXCEPTION 'Замовлення №% порожнє', NEW.order_id;
    END IF;

    IF EXISTS (SELECT 1 FROM order_items WHERE order_id = NEW.order_id AND status <> 'served') THEN
        RAISE EXCEPTION 'Не всі страви замовлення №% подані гостю', NEW.order_id;
    END IF;

    order_sum := fn_order_total(NEW.order_id);
    IF NEW.amount IS NULL THEN
        NEW.amount := order_sum;
    ELSIF NEW.amount <> order_sum THEN
        RAISE EXCEPTION 'Сума оплати (%) не збігається із сумою замовлення (%)', NEW.amount, order_sum;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER payment_before_insert
BEFORE INSERT ON payments
FOR EACH ROW EXECUTE FUNCTION trg_payment_before_insert();

-- Після оплати: замовлення закривається
CREATE OR REPLACE FUNCTION trg_payment_after_insert()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE orders SET status = 'paid', closed_at = NEW.paid_at
    WHERE order_id = NEW.order_id;
    RETURN NULL;
END;
$$;

CREATE TRIGGER payment_after_insert
AFTER INSERT ON payments
FOR EACH ROW EXECUTE FUNCTION trg_payment_after_insert();

-- Оплати незмінні (фінансовий документ)
CREATE OR REPLACE FUNCTION trg_payment_immutable()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Оплати не можна змінювати або видаляти';
END;
$$;

CREATE TRIGGER payment_immutable
BEFORE UPDATE OR DELETE ON payments
FOR EACH ROW EXECUTE FUNCTION trg_payment_immutable();

-- Бронювання: кількість гостей не більша за кількість місць за столиком
CREATE OR REPLACE FUNCTION trg_reservation_seats()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    table_seats integer;
    table_no integer;
BEGIN
    SELECT seats, table_number INTO table_seats, table_no
    FROM cafe_tables WHERE table_id = NEW.table_id;

    IF NEW.guests_count > table_seats THEN
        RAISE EXCEPTION 'Забагато гостей: за столиком №% місць – %, а гостей – %',
            table_no, table_seats, NEW.guests_count;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reservation_seats
BEFORE INSERT OR UPDATE OF table_id, guests_count ON reservations
FOR EACH ROW EXECUTE FUNCTION trg_reservation_seats();