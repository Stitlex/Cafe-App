"""Головна сторінка (панель) – різна для кожної ролі."""
from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from .db import query, query_one

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    if current_user.role in ("cook", "barista"):
        return redirect(url_for("orders.kitchen"))

    stats = query_one("""
        SELECT
            (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE paid_at::date = current_date) AS revenue_today,
            (SELECT COUNT(*) FROM payments WHERE paid_at::date = current_date) AS paid_today,
            (SELECT COUNT(*) FROM orders WHERE status = 'open') AS open_orders,
            (SELECT COUNT(*) FROM reservations WHERE status = 'active'
                                                AND reserved_from::date = current_date) AS reservations_today,
            (SELECT COUNT(*) FROM low_stock_ingredients) AS low_stock,
            (SELECT COALESCE(SUM(revenue), 0) FROM daily_revenue
              WHERE day >= date_trunc('month', current_date)) AS revenue_month,
            (SELECT COALESCE(SUM(revenue), 0) FROM daily_revenue
              WHERE day > current_date - 30) AS revenue_30d,
            (SELECT COALESCE(SUM(orders_count), 0) FROM daily_revenue
              WHERE day > current_date - 30) AS paid_30d
    """)

    open_orders = query("""
        SELECT * FROM order_totals
        WHERE status = 'open' AND (%s OR waiter_id = %s)
        ORDER BY created_at
    """, (current_user.role == "admin", current_user.employee_id))

    reservations = query("""
        SELECT r.*, t.table_number
        FROM reservations r JOIN cafe_tables t ON t.table_id = r.table_id
        WHERE r.status = 'active' AND r.reserved_from::date = current_date
        ORDER BY r.reserved_from
    """)

    ready_items = query("""
        SELECT * FROM kitchen_queue
        WHERE status = 'ready'
          AND (%s OR order_id IN (SELECT order_id FROM orders WHERE waiter_id = %s))
        ORDER BY created_at
    """, (current_user.role == "admin", current_user.employee_id))

    week = query("""
        SELECT d::date AS day, COALESCE(r.revenue, 0) AS revenue
        FROM generate_series(current_date - 6, current_date, interval '1 day') d
        LEFT JOIN daily_revenue r ON r.day = d::date
        ORDER BY d
    """)

    my_shifts = query("""
        SELECT s.* FROM shifts s
        WHERE s.employee_id = %s AND s.shift_date BETWEEN current_date AND current_date + 6
        ORDER BY s.shift_date, s.start_time
    """, (current_user.employee_id,))

    return render_template("dashboard.html", stats=stats, open_orders=open_orders, reservations=reservations,
                           ready_items=ready_items, week=week, my_shifts=my_shifts)
