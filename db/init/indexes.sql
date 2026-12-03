-- indexes.sql : індекси для пришвидшення пошуку та з'єднань

-- Зовнішні ключі (PostgreSQL не створює індекси для FK автоматично)
CREATE INDEX idx_employees_position ON employees (position_id);
CREATE INDEX idx_shifts_date ON shifts (shift_date);
CREATE INDEX idx_dishes_category ON dishes (category_id);
CREATE INDEX idx_dish_ingr_ingredient ON dish_ingredients (ingredient_id);
CREATE INDEX idx_writeoffs_ingredient ON ingredient_writeoffs (ingredient_id);
CREATE INDEX idx_writeoffs_order_item ON ingredient_writeoffs (order_item_id);
CREATE INDEX idx_orders_table ON orders (table_id);
CREATE INDEX idx_orders_waiter ON orders (waiter_id);
CREATE INDEX idx_order_items_order ON order_items (order_id);
CREATE INDEX idx_order_items_dish ON order_items (dish_id);

-- Поля, за якими виконується пошук і фільтрація
CREATE INDEX idx_orders_created_at ON orders (created_at);
CREATE INDEX idx_orders_open ON orders (status) WHERE status = 'open';
CREATE INDEX idx_order_items_active ON order_items (status) WHERE status <> 'served';
CREATE INDEX idx_payments_paid_at ON payments (paid_at);
CREATE INDEX idx_reservations_period ON reservations (reserved_from, reserved_to);
CREATE INDEX idx_reservations_phone ON reservations (guest_phone);
CREATE INDEX idx_writeoffs_created ON ingredient_writeoffs (created_at);
CREATE INDEX idx_dishes_name_lower ON dishes (lower(name));
