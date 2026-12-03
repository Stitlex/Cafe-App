-- seed.sql : тестові дані
-- Облікові записи (логін / пароль):
-- admin / admin123 – адміністратор
-- waiter / waiter123 – офіціант
-- waiter2 / waiter123 – офіціант
-- cooker / cooker123 – кухар
-- cooker2 / cooker123 – кухар
-- barista / barista123 – бариста
SET timezone TO 'Europe/Kyiv';

-- Персонал
INSERT INTO positions (name) VALUES
    ('Адміністратор'),
    ('Офіціант'),
    ('Кухар'),
    ('Бариста');

INSERT INTO employees (last_name, first_name, middle_name, phone, email, hire_date, position_id) VALUES
    ('Коваленко', 'Олена', 'Петрівна', '+380671234501', 'kovalenko@cafe.ua', '2022-03-01', 1),
    ('Шевченко', 'Андрій', 'Іванович', '+380671234502', 'shevchenko@cafe.ua', '2023-05-15', 2),
    ('Бондаренко', 'Марія', 'Олегівна', '+380671234503', 'bondarenko@cafe.ua', '2023-09-01', 2),
    ('Ткаченко', 'Дмитро', 'Сергійович', '+380671234504', 'tkachenko@cafe.ua', '2024-02-10', 4),
    ('Кравченко', 'Ігор', 'Васильович', '+380671234505', 'kravchenko@cafe.ua', '2022-03-01', 3),
    ('Мельник', 'Світлана', 'Андріївна', '+380671234506', 'melnyk@cafe.ua', '2023-01-20', 3),
    ('Олійник', 'Тарас', 'Миколайович', '+380671234507', 'oliinyk@cafe.ua', '2024-06-03', 3),
    ('Лисенко', 'Юлія', 'Романівна', '+380671234508', 'lysenko@cafe.ua', '2025-04-14', 2);

INSERT INTO users (employee_id, username, password_hash, role) VALUES
    (1, 'admin', crypt('admin123', gen_salt('bf', 8)), 'admin'),
    (2, 'waiter', crypt('waiter123', gen_salt('bf', 8)), 'waiter'),
    (3, 'waiter2', crypt('waiter123', gen_salt('bf', 8)), 'waiter'),
    (5, 'cooker', crypt('cooker123', gen_salt('bf', 8)), 'cook'),
    (6, 'cooker2', crypt('cooker123', gen_salt('bf', 8)), 'cook'),
    (4, 'barista', crypt('barista123', gen_salt('bf', 8)), 'barista');

-- Меню
INSERT INTO menu_categories (name, description, sort_order) VALUES
    ('Кава', 'Кавові напої з зерен власного обсмаження', 1),
    ('Чай та напої', 'Чай, лимонади, соки, гарячий шоколад', 2),
    ('Сніданки', 'Подаються з 8:00 до 13:00', 3),
    ('Салати', NULL, 4),
    ('Основні страви', NULL, 5),
    ('Десерти', 'Власне виробництво', 6);

INSERT INTO dishes (category_id, name, description, price, portion_size) VALUES
    (1, 'Еспресо', 'Класичний еспресо', 45.00, 40),
    (1, 'Американо', 'Еспресо з гарячою водою', 55.00, 200),
    (1, 'Капучино', 'Еспресо з молоком і молочною пінкою', 70.00, 250),
    (1, 'Лате', 'Ніжна кава з великою кількістю молока', 75.00, 300),
    (1, 'Флет вайт', 'Подвійний еспресо з молоком', 80.00, 200),
    (1, 'Раф', 'Кава з вершками та ваніллю', 90.00, 300),
    (2, 'Чай чорний', 'Цейлонський чай з лимоном', 45.00, 400),
    (2, 'Чай зелений', 'Китайський зелений чай', 45.00, 400),
    (2, 'Лимонад цитрусовий', 'Лимон, апельсин, газована вода', 85.00, 400),
    (2, 'Апельсиновий фреш', 'Свіжовичавлений сік', 110.00, 300),
    (2, 'Гарячий шоколад', 'Бельгійський шоколад з молоком', 85.00, 250),
    (3, 'Омлет з шинкою та сиром', NULL, 145.00, 250),
    (3, 'Сирники зі сметаною', NULL, 135.00, 220),
    (3, 'Англійський сніданок', 'Яйця, бекон, тости, гриби, томати', 210.00, 400),
    (3, 'Тост з лососем', 'Тост, слабосолений лосось, яйце пашот', 195.00, 200),
    (4, 'Цезар з куркою', NULL, 175.00, 280),
    (4, 'Грецький салат', NULL, 155.00, 260),
    (4, 'Салат з лососем', NULL, 225.00, 250),
    (5, 'Паста карбонара', NULL, 195.00, 320),
    (5, 'Паста з куркою та грибами', NULL, 185.00, 340),
    (5, 'Курячий стейк з картоплею', NULL, 215.00, 380),
    (5, 'Бургер з яловичиною', 'Котлета з яловичини, сир, картопля фрі', 235.00, 400),
    (5, 'Різото з грибами', NULL, 190.00, 320),
    (5, 'Картопля фрі', NULL, 75.00, 150),
    (6, 'Тірамісу', NULL, 135.00, 150),
    (6, 'Чізкейк', 'Класичний Нью-Йорк', 125.00, 150),
    (6, 'Шоколадний фондан', 'Подається з кулькою морозива', 140.00, 120),
    (6, 'Млинці з ягодами', NULL, 115.00, 200);

-- Напої (кава, чай та напої) мають вихід в мілілітрах
UPDATE dishes SET portion_unit = 'мл' WHERE category_id IN (1, 2);

-- Склад
-- Початкові залишки на складі та закупівельні ціни за одиницю
INSERT INTO ingredients (name, unit, price, stock_quantity, min_stock) VALUES
    ('Кавові зерна', 'кг', 820.00, 9, 2),
    ('Молоко', 'л', 44.00, 35, 10),
    ('Вершки', 'л', 150.00, 7, 2),
    ('Цукор', 'кг', 40.00, 11, 2),
    ('Чай чорний', 'кг', 950.00, 1.6, 0.3),
    ('Чай зелений', 'кг', 1080.00, 1.1, 0.3),
    ('Лимон', 'шт', 13.00, 45, 10),
    ('Апельсин', 'шт', 15.00, 35, 10),
    ('Яйце', 'шт', 5.50, 210, 60),
    ('Борошно', 'кг', 25.00, 22, 5),
    ('Масло вершкове', 'кг', 425.00, 7, 2),
    ('Сир твердий', 'кг', 395.00, 4.5, 1),
    ('Сир кисломолочний', 'кг', 170.00, 6, 2),
    ('Шинка', 'кг', 340.00, 3.5, 1),
    ('Бекон', 'кг', 370.00, 3.5, 1),
    ('Куряче філе', 'кг', 190.00, 9, 3),
    ('Лосось', 'кг', 1010.00, 2.7, 1),
    ('Яловичина', 'кг', 430.00, 7, 2),
    ('Картопля', 'кг', 23.00, 27, 8),
    ('Помідори', 'кг', 90.00, 7, 2),
    ('Огірки', 'кг', 72.00, 6, 2),
    ('Салат айсберг', 'шт', 50.00, 18, 5),
    ('Пармезан', 'кг', 1180.00, 1.8, 0.5),
    ('Оливкова олія', 'л', 390.00, 5, 1),
    ('Хліб тостовий', 'шт', 10.00, 50, 15),
    ('Паста спагеті', 'кг', 98.00, 7, 2),
    ('Шоколад чорний', 'кг', 575.00, 2.5, 0.5),
    ('Ягоди заморожені', 'кг', 215.00, 3.5, 1),
    ('Маскарпоне', 'кг', 540.00, 1.1, 1.5),
    ('Печиво савоярді', 'кг', 460.00, 0.9, 1),
    ('Рис арборіо', 'кг', 165.00, 7, 2),
    ('Гриби печериці', 'кг', 115.00, 0.9, 1.5);

-- Рецептури (кількість на 1 порцію)
INSERT INTO dish_ingredients (dish_id, ingredient_id, quantity)
SELECT d.dish_id, i.ingredient_id, v.qty
FROM (VALUES
    ('Еспресо', 'Кавові зерна', 0.009),
    ('Американо', 'Кавові зерна', 0.009),
    ('Капучино', 'Кавові зерна', 0.009), ('Капучино', 'Молоко', 0.15),
    ('Лате', 'Кавові зерна', 0.009), ('Лате', 'Молоко', 0.2),
    ('Флет вайт', 'Кавові зерна', 0.018), ('Флет вайт', 'Молоко', 0.12),
    ('Раф', 'Кавові зерна', 0.009), ('Раф', 'Вершки', 0.1), ('Раф', 'Цукор', 0.01),
    ('Чай чорний', 'Чай чорний', 0.005), ('Чай чорний', 'Лимон', 0.25),
    ('Чай зелений', 'Чай зелений', 0.005),
    ('Лимонад цитрусовий', 'Лимон', 1), ('Лимонад цитрусовий', 'Апельсин', 1), ('Лимонад цитрусовий', 'Цукор', 0.03),
    ('Апельсиновий фреш', 'Апельсин', 3),
    ('Гарячий шоколад', 'Шоколад чорний', 0.04), ('Гарячий шоколад', 'Молоко', 0.2),
    ('Омлет з шинкою та сиром', 'Яйце', 3), ('Омлет з шинкою та сиром', 'Шинка', 0.05),
    ('Омлет з шинкою та сиром', 'Сир твердий', 0.03), ('Омлет з шинкою та сиром', 'Масло вершкове', 0.01),
    ('Сирники зі сметаною', 'Сир кисломолочний', 0.2), ('Сирники зі сметаною', 'Яйце', 1),
    ('Сирники зі сметаною', 'Борошно', 0.03), ('Сирники зі сметаною', 'Цукор', 0.02), ('Сирники зі сметаною', 'Масло вершкове', 0.02),
    ('Англійський сніданок', 'Яйце', 2), ('Англійський сніданок', 'Бекон', 0.08), ('Англійський сніданок', 'Хліб тостовий', 2),
    ('Англійський сніданок', 'Помідори', 0.1), ('Англійський сніданок', 'Гриби печериці', 0.05), ('Англійський сніданок', 'Масло вершкове', 0.01),
    ('Тост з лососем', 'Хліб тостовий', 2), ('Тост з лососем', 'Лосось', 0.06), ('Тост з лососем', 'Сир кисломолочний', 0.03), ('Тост з лососем', 'Яйце', 1),
    ('Цезар з куркою', 'Куряче філе', 0.12), ('Цезар з куркою', 'Салат айсберг', 0.5), ('Цезар з куркою', 'Пармезан', 0.02),
    ('Цезар з куркою', 'Хліб тостовий', 1), ('Цезар з куркою', 'Яйце', 1), ('Цезар з куркою', 'Оливкова олія', 0.02),
    ('Грецький салат', 'Помідори', 0.12), ('Грецький салат', 'Огірки', 0.1), ('Грецький салат', 'Сир твердий', 0.06), ('Грецький салат', 'Оливкова олія', 0.02),
    ('Салат з лососем', 'Лосось', 0.07), ('Салат з лососем', 'Салат айсберг', 0.5), ('Салат з лососем', 'Огірки', 0.06), ('Салат з лососем', 'Оливкова олія', 0.02),
    ('Паста карбонара', 'Паста спагеті', 0.12), ('Паста карбонара', 'Бекон', 0.07), ('Паста карбонара', 'Яйце', 2),
    ('Паста карбонара', 'Пармезан', 0.03), ('Паста карбонара', 'Вершки', 0.05),
    ('Паста з куркою та грибами', 'Паста спагеті', 0.12), ('Паста з куркою та грибами', 'Куряче філе', 0.1),
    ('Паста з куркою та грибами', 'Гриби печериці', 0.06), ('Паста з куркою та грибами', 'Вершки', 0.08),
    ('Курячий стейк з картоплею', 'Куряче філе', 0.2), ('Курячий стейк з картоплею', 'Картопля', 0.2),
    ('Курячий стейк з картоплею', 'Масло вершкове', 0.02), ('Курячий стейк з картоплею', 'Оливкова олія', 0.01),
    ('Бургер з яловичиною', 'Яловичина', 0.18), ('Бургер з яловичиною', 'Хліб тостовий', 2), ('Бургер з яловичиною', 'Сир твердий', 0.03),
    ('Бургер з яловичиною', 'Помідори', 0.05), ('Бургер з яловичиною', 'Картопля', 0.2), ('Бургер з яловичиною', 'Оливкова олія', 0.03),
    ('Різото з грибами', 'Рис арборіо', 0.1), ('Різото з грибами', 'Гриби печериці', 0.1), ('Різото з грибами', 'Пармезан', 0.03),
    ('Різото з грибами', 'Масло вершкове', 0.02), ('Різото з грибами', 'Вершки', 0.04),
    ('Картопля фрі', 'Картопля', 0.2), ('Картопля фрі', 'Оливкова олія', 0.03),
    ('Тірамісу', 'Маскарпоне', 0.08), ('Тірамісу', 'Печиво савоярді', 0.04), ('Тірамісу', 'Яйце', 1),
    ('Тірамісу', 'Кавові зерна', 0.005), ('Тірамісу', 'Цукор', 0.02),
    ('Чізкейк', 'Сир кисломолочний', 0.12), ('Чізкейк', 'Яйце', 1), ('Чізкейк', 'Цукор', 0.03),
    ('Чізкейк', 'Масло вершкове', 0.02), ('Чізкейк', 'Борошно', 0.02),
    ('Шоколадний фондан', 'Шоколад чорний', 0.05), ('Шоколадний фондан', 'Масло вершкове', 0.03), ('Шоколадний фондан', 'Яйце', 1),
    ('Шоколадний фондан', 'Борошно', 0.02), ('Шоколадний фондан', 'Цукор', 0.02),
    ('Млинці з ягодами', 'Борошно', 0.05), ('Млинці з ягодами', 'Молоко', 0.1), ('Млинці з ягодами', 'Яйце', 1),
    ('Млинці з ягодами', 'Ягоди заморожені', 0.07), ('Млинці з ягодами', 'Цукор', 0.02)
) AS v(dish, ingr, qty)
JOIN dishes d ON d.name = v.dish
JOIN ingredients i ON i.name = v.ingr;

-- Списання (зіпсовано / інвентаризація) – тригер зменшує залишки
INSERT INTO ingredient_writeoffs (ingredient_id, quantity, reason, employee_id, comment, created_at)
SELECT i.ingredient_id, v.qty, v.reason, v.emp, v.comment, now() - v.ago
FROM (VALUES
    ('Молоко', 3.0, 'spoilage', 5, 'Минув термін придатності', interval '15 days'),
    ('Помідори', 1.2, 'spoilage', 6, 'Зіпсувались', interval '12 days'),
    ('Лосось', 0.3, 'spoilage', 5, 'Порушення температурного режиму', interval '10 days'),
    ('Салат айсберг', 2, 'spoilage', 6, 'Зів''яв', interval '8 days'),
    ('Хліб тостовий', 4, 'inventory', 1, 'Нестача за інвентаризацією', interval '7 days'),
    ('Гриби печериці', 0.2, 'spoilage', 5, 'Зіпсувались', interval '6 days'),
    ('Яйце', 6, 'spoilage', 6, 'Розбиті при розвантаженні', interval '3 days'),
    ('Маскарпоне', 0.3, 'inventory', 1, 'Нестача за інвентаризацією', interval '1 day')
) AS v(ingr, qty, reason, emp, comment, ago)
JOIN ingredients i ON i.name = v.ingr;

-- Зал
INSERT INTO cafe_tables (table_number, seats, location) VALUES
    (1, 2, 'зала'), (2, 2, 'зала'), (3, 4, 'зала'), (4, 4, 'зала'), (5, 4, 'зала'), (6, 6, 'зала'),
    (7, 2, 'тераса'), (8, 4, 'тераса'), (9, 4, 'тераса'),
    (10, 6, 'VIP'), (11, 8, 'VIP'), (12, 2, 'зала');

-- Бронювання: минулі (завершені/скасовані) і майбутні (активні)
INSERT INTO reservations (table_id, guest_name, guest_phone, guests_count, reserved_from, reserved_to, status, created_by, created_at)
VALUES
    (6, 'Олександр Гончаренко', '+380501110001', 5, current_date - 6 + time '18:00', current_date - 6 + time '20:00', 'completed', 2, now() - interval '9 days'),
    (10, 'Ірина Павленко', '+380501110002', 6, current_date - 5 + time '19:00', current_date - 5 + time '22:00', 'completed', 3, now() - interval '8 days'),
    (3, 'Василь Мороз', '+380501110003', 3, current_date - 3 + time '13:00', current_date - 3 + time '14:30', 'cancelled', 2, now() - interval '5 days'),
    (11, 'Компанія «ТехноСвіт»', '+380441110004', 8, current_date - 2 + time '17:00', current_date - 2 + time '21:00', 'completed', 1, now() - interval '7 days'),
    (4, 'Наталія Кузьменко', '+380501110005', 4, current_date + 0 + time '19:00', current_date + 0 + time '21:00', 'active', 2, now() - interval '1 day'),
    (8, 'Роман Білик', '+380501110006', 3, current_date + 1 + time '12:00', current_date + 1 + time '13:30', 'active', 3, now() - interval '2 hours'),
    (10, 'Світлана Ярошенко', '+380501110007', 6, current_date + 1 + time '18:00', current_date + 1 + time '21:00', 'active', 2, now() - interval '1 day'),
    (1, 'Максим Остапчук', '+380501110008', 2, current_date + 2 + time '20:00', current_date + 2 + time '22:00', 'active', 3, now()),
    (11, 'Анна Демченко', '+380501110009', 7, current_date + 3 + time '15:00', current_date + 3 + time '18:00', 'active', 1, now()),
    (6, 'Дмитро Зінченко', '+380501110010', 5, current_date + 5 + time '19:30', current_date + 5 + time '22:00', 'active', 2, now());

-- Зміни (2 тижні назад і 2 тижні вперед)
-- Адміністратор – ранкові зміни в будні; офіціанти й кухарі чергуються
INSERT INTO shifts (employee_id, shift_date, start_time, end_time, name)
SELECT a.employee_id, s.d, s.st, s.en, s.nm
FROM (
    SELECT d::date AS d, t.st, t.en, t.nm
    FROM generate_series(current_date - 14, current_date + 14, interval '1 day') AS d
    CROSS JOIN (VALUES (time '08:00', time '15:00', 'Ранкова'),
                       (time '15:00', time '22:00', 'Вечірня')) AS t(st, en, nm)
) s
JOIN LATERAL (
    SELECT 1 AS employee_id WHERE s.nm = 'Ранкова' AND EXTRACT(ISODOW FROM s.d) <= 5
    UNION ALL
    SELECT unnest(CASE WHEN ((s.d - current_date) % 2 = 0) = (s.nm = 'Ранкова')
                       THEN ARRAY[2, 4, 5] ELSE ARRAY[3, 8, 6] END)
    UNION ALL
    SELECT 7 WHERE EXTRACT(ISODOW FROM s.d) >= 6 AND s.nm = 'Вечірня'
) a ON true;

-- Історія замовлень за 60 днів
-- Генерується псевдовипадково (setseed – щоб дані були однаковими при кожному запуску)
DO $$
DECLARE
    cur_day date;
    orders_today int;
    new_order int;
    created_ts timestamptz;
    waiter_ids int[] := ARRAY[2, 3, 8];
    cook_ids int[] := ARRAY[5, 6, 7];
    barista_id int := 4;
    item_dish int;
    waiter_emp int;
    dish_ids int[];
    table_ref int;
    items_cnt int;
    hour_of_day double precision;
    is_cancelled boolean;
BEGIN
    PERFORM setseed(0.42);
    SELECT array_agg(dish_id ORDER BY dish_id) INTO dish_ids FROM dishes;

    -- 60 днів історії, включно з сьогоднішнім днем (до поточного моменту)
    FOR cur_day IN SELECT generate_series(current_date - 60, current_date, interval '1 day')::date LOOP
        orders_today := 14 + floor(random() * 14)::int
               + CASE WHEN EXTRACT(ISODOW FROM cur_day) >= 5 THEN 10 ELSE 0 END;

        FOR i IN 1..orders_today LOOP
            -- пікові години: сніданок 9-11, обід 13-15, вечір 18-20
            hour_of_day := CASE floor(random() * 4)::int
                          WHEN 0 THEN 8.5 + random() * 3
                          WHEN 1 THEN 12.5 + random() * 3
                          WHEN 2 THEN 17.5 + random() * 3.5
                          ELSE 8.5 + random() * 12.5 END;
            created_ts := cur_day + make_interval(secs => hour_of_day * 3600);
            -- сьогодні: лише замовлення, які вже встигли оплатити (не пізніше ніж 1,5 год тому)
            CONTINUE WHEN created_ts > now() - interval '90 minutes';
            waiter_emp := waiter_ids[1 + floor(random() * 3)::int];
            table_ref := CASE WHEN random() < 0.12 THEN NULL ELSE 1 + floor(random() * 12)::int END;

            INSERT INTO orders (table_id, waiter_id, guests_count, created_at)
            VALUES (table_ref, waiter_emp, 1 + floor(random() * 4)::int, created_ts)
            RETURNING order_id INTO new_order;

            is_cancelled := random() < 0.04; -- частина замовлень скасована (гість пішов)
            items_cnt := 1 + floor(random() * 4)::int;
            FOR j IN 1..items_cnt LOOP
                item_dish := dish_ids[1 + floor(random() * array_length(dish_ids, 1))::int];
                -- напої (вихід у мл) готує бариста, страви – кухарі
                INSERT INTO order_items (order_id, dish_id, quantity, status, cook_id, created_at)
                VALUES (new_order,
                        item_dish,
                        CASE WHEN random() < 0.8 THEN 1 ELSE 2 END,
                        CASE WHEN is_cancelled THEN 'waiting' ELSE 'served' END,
                        CASE WHEN is_cancelled THEN NULL
                             WHEN (SELECT portion_unit FROM dishes WHERE dish_id = item_dish) = 'мл' THEN barista_id
                             ELSE cook_ids[1 + floor(random() * 3)::int] END,
                        created_ts);
            END LOOP;

            IF is_cancelled THEN
                UPDATE orders SET status = 'cancelled', closed_at = created_ts + interval '10 minutes'
                WHERE order_id = new_order;
            ELSE
                INSERT INTO payments (order_id, method, paid_at, employee_id)
                VALUES (new_order,
                        CASE WHEN random() < 0.65 THEN 'card' ELSE 'cash' END,
                        created_ts + make_interval(mins => 25 + floor(random() * 60)::int),
                        waiter_emp);
            END IF;
        END LOOP;
    END LOOP;
END;
$$;

-- Поточні відкриті замовлення (для демонстрації кухні)
DO $$
DECLARE
    o1 int; o2 int; o3 int;
    it int;
BEGIN
    INSERT INTO orders (table_id, waiter_id, guests_count, created_at, comment)
    VALUES (2, 2, 2, now() - interval '25 minutes', NULL) RETURNING order_id INTO o1;
    INSERT INTO orders (table_id, waiter_id, guests_count, created_at, comment)
    VALUES (5, 3, 3, now() - interval '12 minutes', 'Гість має алергію на горіхи') RETURNING order_id INTO o2;
    INSERT INTO orders (table_id, waiter_id, guests_count, created_at, comment)
    VALUES (8, 2, 4, now() - interval '5 minutes', 'Подати все одночасно') RETURNING order_id INTO o3;

    -- Замовлення 1: усе подано, можна оплатити
    INSERT INTO order_items (order_id, dish_id, quantity, created_at)
    SELECT o1, dish_id, 1, now() - interval '25 minutes' FROM dishes WHERE name IN ('Капучино', 'Сирники зі сметаною');
    FOR it IN SELECT oi.order_item_id FROM order_items oi WHERE oi.order_id = o1 LOOP
        UPDATE order_items SET status = 'cooking',
               cook_id = CASE WHEN (SELECT portion_unit FROM dishes d WHERE d.dish_id = order_items.dish_id) = 'мл' THEN 4 ELSE 5 END
        WHERE order_item_id = it;
        UPDATE order_items SET status = 'ready' WHERE order_item_id = it;
        UPDATE order_items SET status = 'served' WHERE order_item_id = it;
    END LOOP;

    -- Замовлення 2: одна страва готується, одна готова, одна чекає
    INSERT INTO order_items (order_id, dish_id, quantity, created_at, comment)
    SELECT o2, dish_id, q, now() - interval '12 minutes', c
    FROM (VALUES ('Паста карбонара', 1, NULL), ('Грецький салат', 1, 'Без цибулі'),
                 ('Лимонад цитрусовий', 2, 'Без льоду')) v(n, q, c)
    JOIN dishes ON name = v.n;
    UPDATE order_items SET status = 'cooking', cook_id = 6
    WHERE order_id = o2 AND dish_id = (SELECT dish_id FROM dishes WHERE name = 'Паста карбонара');
    UPDATE order_items SET status = 'cooking', cook_id = 4
    WHERE order_id = o2 AND dish_id = (SELECT dish_id FROM dishes WHERE name = 'Лимонад цитрусовий');
    UPDATE order_items SET status = 'ready'
    WHERE order_id = o2 AND dish_id = (SELECT dish_id FROM dishes WHERE name = 'Лимонад цитрусовий');

    -- Замовлення 3: щойно створене, все чекає
    INSERT INTO order_items (order_id, dish_id, quantity, created_at, comment)
    SELECT o3, dish_id, q, now() - interval '5 minutes', c
    FROM (VALUES ('Бургер з яловичиною', 2, 'Один – medium, один – well done'), ('Цезар з куркою', 1, 'Соус окремо'),
                 ('Американо', 2, NULL), ('Тірамісу', 1, NULL)) v(n, q, c)
    JOIN dishes ON name = v.n;
END;
$$;

ANALYZE;
