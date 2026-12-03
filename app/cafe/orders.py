"""Замовлення, кухня, оплата."""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import role_required
from .db import DBError, execute, query, query_one, transaction

bp = Blueprint("orders", __name__)


@bp.route("/orders")
@role_required("admin", "waiter")
def list_orders():
    f = {
        "date_from": request.args.get("date_from", (date.today() - timedelta(days=1)).isoformat()),
        "date_to": request.args.get("date_to", date.today().isoformat()),
        "status": request.args.get("status", ""),
        "waiter_id": request.args.get("waiter_id", ""),
        "table": request.args.get("table", ""),
    }
    rows = query("""
        SELECT * FROM order_totals
        WHERE created_at::date BETWEEN %(date_from)s AND %(date_to)s
          AND (%(status)s = '' OR status = %(status)s)
          AND (%(waiter_id)s = '' OR waiter_id = NULLIF(%(waiter_id)s, '')::int)
          AND (%(table)s = '' OR table_number = NULLIF(%(table)s, '')::int)
        ORDER BY created_at DESC
        LIMIT 500
    """, f)
    waiters = query("""SELECT DISTINCT e.employee_id, e.last_name || ' ' || e.first_name AS name
                       FROM employees e JOIN orders o ON o.waiter_id = e.employee_id ORDER BY name""")
    total = sum(r["total"] for r in rows if r["status"] == "paid")
    return render_template("orders.html", rows=rows, f=f, waiters=waiters, total=total)


@bp.route("/orders/new", methods=["GET", "POST"])
@role_required("admin", "waiter")
def new_order():
    if request.method == "POST":
        table_id = request.form.get("table_id") or None
        if table_id and query_one("SELECT 1 FROM orders WHERE table_id = %s AND status = 'open'", (table_id,)):
            raise DBError("За цим столиком уже є відкрите замовлення")
        row = execute("""
            INSERT INTO orders (table_id, waiter_id, guests_count, comment)
            VALUES (%s, %s, %s, %s) RETURNING order_id
        """, (table_id, current_user.employee_id, request.form.get("guests_count") or 1,
              request.form.get("comment") or None))
        flash(f"Замовлення №{row['order_id']} відкрито. Додайте страви.", "success")
        return redirect(url_for("orders.order_detail", id=row["order_id"]))
    tables = query("""
        SELECT t.*, EXISTS (SELECT 1 FROM orders o WHERE o.table_id = t.table_id AND o.status = 'open') AS busy
        FROM cafe_tables t WHERE t.is_active ORDER BY t.table_number
    """)
    return render_template("order_new.html", tables=tables, selected=request.args.get("table_id", ""))


@bp.route("/orders/<int:id>")
@role_required("admin", "waiter")
def order_detail(id):
    order = query_one("""
        SELECT v.*, o.comment, o.table_id FROM order_totals v JOIN orders o ON o.order_id = v.order_id
        WHERE v.order_id = %s
    """, (id,)) or abort(404)
    items = query("""
        SELECT oi.*, d.name AS dish_name, oi.quantity * oi.unit_price AS amount,
               e.last_name || ' ' || e.first_name AS cook_name
        FROM order_items oi
        JOIN dishes d ON d.dish_id = oi.dish_id
        LEFT JOIN employees e ON e.employee_id = oi.cook_id
        WHERE oi.order_id = %s
        ORDER BY oi.order_item_id
    """, (id,))
    payment = query_one("""
        SELECT p.*, e.last_name || ' ' || e.first_name AS employee_name
        FROM payments p JOIN employees e ON e.employee_id = p.employee_id WHERE p.order_id = %s
    """, (id,))
    dishes = query("""
        SELECT d.dish_id, d.name, d.price, c.name AS category
        FROM dishes d JOIN menu_categories c ON c.category_id = d.category_id
        WHERE d.is_available ORDER BY c.sort_order, d.name
    """)
    all_served = items and all(i["status"] == "served" for i in items)
    return render_template("order_detail.html", order=order, items=items, payment=payment,
                           dishes=dishes, all_served=all_served)


@bp.route("/orders/<int:id>/items", methods=["POST"])
@role_required("admin", "waiter")
def add_item(id):
    # Ціну з меню підставляє тригер order_item_before_insert
    execute("INSERT INTO order_items (order_id, dish_id, quantity, comment) VALUES (%s, %s, %s, %s)",
            (id, request.form["dish_id"], request.form.get("quantity") or 1,
             request.form.get("comment", "").strip() or None))
    flash("Страву додано – вона з'явилась у черзі кухні", "success")
    return redirect(url_for("orders.order_detail", id=id))


@bp.route("/orders/<int:id>/comment", methods=["POST"])
@role_required("admin", "waiter")
def order_comment(id):
    # Тригер order_before_update не дозволить змінити закрите замовлення
    execute("UPDATE orders SET comment = %s WHERE order_id = %s",
            (request.form.get("comment", "").strip() or None, id))
    flash("Коментар до замовлення збережено", "success")
    return redirect(url_for("orders.order_detail", id=id))


@bp.route("/orders/items/<int:item_id>/comment", methods=["POST"])
@role_required("admin", "waiter")
def item_comment(item_id):
    row = execute("UPDATE order_items SET comment = %s WHERE order_item_id = %s RETURNING order_id",
                  (request.form.get("comment", "").strip() or None, item_id))
    flash("Коментар до страви збережено", "success")
    return redirect(url_for("orders.order_detail", id=row["order_id"]))


@bp.route("/orders/items/<int:item_id>/delete", methods=["POST"])
@role_required("admin", "waiter")
def delete_item(item_id):
    row = execute("DELETE FROM order_items WHERE order_item_id = %s RETURNING order_id", (item_id,))
    flash("Позицію видалено", "success")
    return redirect(url_for("orders.order_detail", id=row["order_id"]))


@bp.route("/orders/items/<int:item_id>/served", methods=["POST"])
@role_required("admin", "waiter")
def serve_item(item_id):
    row = execute("UPDATE order_items SET status = 'served' WHERE order_item_id = %s RETURNING order_id", (item_id,))
    return redirect(request.referrer or url_for("orders.order_detail", id=row["order_id"]))


@bp.route("/orders/<int:id>/pay", methods=["POST"])
@role_required("admin", "waiter")
def pay(id):
    # Тригери перевіряють суму та статуси страв і закривають замовлення
    execute("INSERT INTO payments (order_id, amount, method, employee_id) VALUES (%s, %s, %s, %s)",
            (id, request.form["amount"], request.form["method"], current_user.employee_id))
    flash(f"Замовлення №{id} оплачено", "success")
    return redirect(url_for("orders.order_detail", id=id))


@bp.route("/orders/<int:id>/cancel", methods=["POST"])
@role_required("admin", "waiter")
def cancel(id):
    execute("UPDATE orders SET status = 'cancelled' WHERE order_id = %s", (id,))
    flash(f"Замовлення №{id} скасовано", "warning")
    return redirect(url_for("orders.order_detail", id=id))


# Кухня

AREA_OF_ROLE = {"cook": "kitchen", "barista": "bar"} # кухар готує страви, бариста – напої


@bp.route("/kitchen")
@role_required("admin", "cook", "barista")
def kitchen():
    # кухар і бариста бачать лише свою чергу, адміністратор може вибрати
    area = AREA_OF_ROLE.get(current_user.role) or request.args.get("area", "all")
    if area not in ("all", "kitchen", "bar"):
        area = "all"
    items = query("""SELECT * FROM kitchen_queue WHERE %(area)s = 'all' OR area = %(area)s
                     ORDER BY created_at, order_item_id""", {"area": area})
    columns = {s: [i for i in items if i["status"] == s] for s in ("waiting", "cooking", "ready")}
    # Загальні коментарі до замовлень показуються окремо – по одному на замовлення
    order_notes = {}
    for i in items:
        if i["comment"] and i["order_id"] not in order_notes:
            order_notes[i["order_id"]] = {"table_number": i["table_number"], "comment": i["comment"]}
    return render_template("kitchen.html", columns=columns, order_notes=order_notes, area=area)


@bp.route("/kitchen/<int:item_id>/<action>", methods=["POST"])
@role_required("admin", "cook", "barista")
def kitchen_action(item_id, action):
    own_area = AREA_OF_ROLE.get(current_user.role)
    if own_area:
        item = query_one("SELECT area FROM kitchen_queue WHERE order_item_id = %s", (item_id,))
        if item and item["area"] != own_area:
            abort(403)
    if action == "start":
        # Під час переходу в «готується» тригер списує інгредієнти; якщо їх бракує – помилка
        with transaction() as cur:
            cur.execute("""UPDATE order_items SET status = 'cooking', cook_id = %s
                           WHERE order_item_id = %s RETURNING dish_id""",
                        (current_user.employee_id, item_id))
    elif action == "ready":
        execute("UPDATE order_items SET status = 'ready' WHERE order_item_id = %s", (item_id,))
    else:
        abort(400)
    return redirect(request.referrer or url_for("orders.kitchen"))
