-- views.sql : представлення (VIEW)

-- Замовлення з підсумками
CREATE VIEW order_totals AS
SELECT o.order_id,
       o.created_at,
       o.closed_at,
       o.status,
       o.guests_count,
       t.table_number,
       o.waiter_id,
       e.last_name || ' ' || e.first_name AS waiter_name,
       COUNT(oi.order_item_id) AS items_count,
       COALESCE(SUM(oi.quantity * oi.unit_price), 0)::numeric(10,2) AS total,
       p.method AS payment_method
FROM orders o
LEFT JOIN cafe_tables t ON t.table_id = o.table_id
JOIN employees e ON e.employee_id = o.waiter_id
LEFT JOIN order_items oi ON oi.order_id = o.order_id
LEFT JOIN payments p ON p.order_id = o.order_id
GROUP BY o.order_id, t.table_number, e.last_name, e.first_name, p.method;

-- Інгредієнти, залишок яких нижчий за мінімальний
CREATE VIEW low_stock_ingredients AS
SELECT i.ingredient_id,
       i.name,
       i.unit,
       i.stock_quantity,
       i.min_stock,
       (i.min_stock - i.stock_quantity)::numeric(10,3) AS shortage,
       i.price
FROM ingredients i
WHERE i.stock_quantity < i.min_stock;

-- Виторг по днях
CREATE VIEW daily_revenue AS
SELECT (p.paid_at AT TIME ZONE 'Europe/Kyiv')::date AS day,
       COUNT(*) AS orders_count,
       SUM(p.amount)::numeric(12,2) AS revenue,
       SUM(p.amount) FILTER (WHERE p.method = 'cash')::numeric(12,2) AS cash,
       SUM(p.amount) FILTER (WHERE p.method = 'card')::numeric(12,2) AS card,
       ROUND(AVG(p.amount), 2) AS avg_check
FROM payments p
GROUP BY 1;

-- Черга кухні та бару (напої – страви з виходом у мл – готує бариста)
CREATE VIEW kitchen_queue AS
SELECT oi.order_item_id,
       oi.order_id,
       t.table_number,
       d.name AS dish_name,
       CASE WHEN d.portion_unit = 'мл' THEN 'bar' ELSE 'kitchen' END AS area,
       oi.quantity,
       oi.status,
       oi.cook_id,
       ce.last_name || ' ' || ce.first_name AS cook_name,
       oi.created_at,
       EXTRACT(EPOCH FROM (now() - oi.created_at))::int / 60 AS waiting_minutes,
       o.comment,
       oi.comment AS item_comment
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id AND o.status = 'open'
JOIN dishes d ON d.dish_id = oi.dish_id
LEFT JOIN cafe_tables t ON t.table_id = o.table_id
LEFT JOIN employees ce ON ce.employee_id = oi.cook_id
WHERE oi.status IN ('waiting', 'cooking', 'ready');
