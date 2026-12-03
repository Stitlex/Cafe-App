"""Склад: надходження та списання інгредієнтів."""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import role_required
from .db import execute, query, query_one

bp = Blueprint("storage", __name__, url_prefix="/storage")


# Списання

@bp.route("/writeoffs")
@role_required("admin", "cook", "barista")
def writeoffs():
    f = {
        "date_from": request.args.get("date_from", (date.today() - timedelta(days=7)).isoformat()),
        "date_to": request.args.get("date_to", date.today().isoformat()),
        "reason": request.args.get("reason", ""),
        "ingredient_id": request.args.get("ingredient_id", ""),
    }
    rows = query("""
        SELECT w.*, i.name AS ingredient, i.unit, e.last_name || ' ' || e.first_name AS employee,
               oi.order_id, d.name AS dish_name
        FROM ingredient_writeoffs w
        JOIN ingredients i ON i.ingredient_id = w.ingredient_id
        LEFT JOIN employees e ON e.employee_id = w.employee_id
        LEFT JOIN order_items oi ON oi.order_item_id = w.order_item_id
        LEFT JOIN dishes d ON d.dish_id = oi.dish_id
        WHERE w.created_at::date BETWEEN %(date_from)s AND %(date_to)s
          AND (%(reason)s = '' OR w.reason = %(reason)s)
          AND (%(ingredient_id)s = '' OR w.ingredient_id = NULLIF(%(ingredient_id)s, '')::int)
        ORDER BY w.created_at DESC
        LIMIT 500
    """, f)
    ingredients = query("SELECT ingredient_id, name, unit, stock_quantity FROM ingredients ORDER BY name")
    return render_template("writeoffs.html", rows=rows, f=f, ingredients=ingredients)


@bp.route("/writeoffs/new", methods=["POST"])
@role_required("admin", "cook", "barista")
def writeoff_new():
    reason = request.form["reason"]
    if reason not in ("spoilage", "inventory"):
        abort(400)
    # Тригер writeoff_apply перевіряє залишок і зменшує його
    execute("""INSERT INTO ingredient_writeoffs (ingredient_id, quantity, reason, employee_id, comment)
               VALUES (%s, %s, %s, %s, %s)""",
            (request.form["ingredient_id"], request.form["quantity"], reason,
             current_user.employee_id, request.form.get("comment") or None))
    flash("Списання проведено, залишок на складі зменшено", "success")
    return redirect(url_for("storage.writeoffs"))


# Надходження на склад

@bp.route("/restock", methods=["GET", "POST"])
@role_required("admin")
def restock():
    if request.method == "POST":
        # Функція fn_restock збільшує залишок і, якщо вказано, оновлює закупівельну ціну
        execute("SELECT fn_restock(%s, %s, %s)",
                (request.form["ingredient_id"], request.form["quantity"],
                 request.form.get("price") or None))
        ing = query_one("SELECT name, unit, stock_quantity FROM ingredients WHERE ingredient_id = %s",
                        (request.form["ingredient_id"],))
        flash(f"Надходження проведено: «{ing['name']}» тепер {ing['stock_quantity']:g} {ing['unit']}", "success")
        return redirect(url_for("storage.restock"))
    ingredients = query("""SELECT ingredient_id, name, unit, price, stock_quantity, min_stock,
                                  stock_quantity < min_stock AS is_low
                           FROM ingredients ORDER BY is_low DESC, name""")
    return render_template("restock.html", ingredients=ingredients,
                           selected=request.args.get("ingredient_id", ""))