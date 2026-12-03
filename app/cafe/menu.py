"""Меню кафе та рецептури страв."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import login_required

from .auth import role_required
from .db import execute, query, query_one

bp = Blueprint("menu", __name__, url_prefix="/menu")


@bp.route("/")
@login_required
def menu():
    f = {
        "q": request.args.get("q", "").strip(),
        "category": request.args.get("category", ""),
        "price_min": request.args.get("price_min", ""),
        "price_max": request.args.get("price_max", ""),
        "available": request.args.get("available", ""),
    }
    dishes = query("""
        SELECT d.*, c.name AS category, c.sort_order, fn_portions_available(d.dish_id) AS portions_available
        FROM dishes d
        JOIN menu_categories c ON c.category_id = d.category_id
        WHERE (%(q)s = '' OR d.name ILIKE '%%' || %(q)s || '%%' OR d.description ILIKE '%%' || %(q)s || '%%')
          AND (%(category)s = '' OR d.category_id = NULLIF(%(category)s, '')::int)
          AND (%(price_min)s = '' OR d.price >= NULLIF(%(price_min)s, '')::numeric)
          AND (%(price_max)s = '' OR d.price <= NULLIF(%(price_max)s, '')::numeric)
          AND (%(available)s = '' OR d.is_available)
        ORDER BY c.sort_order, d.name
    """, f)
    categories = query("SELECT * FROM menu_categories ORDER BY sort_order")
    grouped = {}
    for d in dishes:
        grouped.setdefault(d["category"], []).append(d)
    return render_template("menu.html", grouped=grouped, categories=categories, f=f, total=len(dishes))


@bp.route("/dish/<int:id>")
@login_required
def dish_detail(id):
    dish = query_one("""
        SELECT d.*, c.name AS category, fn_portions_available(d.dish_id) AS portions_available
        FROM dishes d
        JOIN menu_categories c ON c.category_id = d.category_id
        WHERE d.dish_id = %s
    """, (id,)) or abort(404)
    recipe = query("""
        SELECT i.ingredient_id, i.name, i.unit, di.quantity, i.stock_quantity
        FROM dish_ingredients di
        JOIN ingredients i ON i.ingredient_id = di.ingredient_id
        WHERE di.dish_id = %s
        ORDER BY i.name
    """, (id,))
    ingredients = query("SELECT ingredient_id, name, unit FROM ingredients ORDER BY name")
    sales = query_one("""
        SELECT COALESCE(SUM(oi.quantity), 0) AS qty, COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS revenue
        FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
        WHERE oi.dish_id = %s AND o.status = 'paid' AND o.created_at >= current_date - 30
    """, (id,))
    return render_template("dish_detail.html", dish=dish, recipe=recipe, ingredients=ingredients, sales=sales)


@bp.route("/dish/<int:id>/recipe", methods=["POST"])
@role_required("admin")
def recipe_add(id):
    execute("""
        INSERT INTO dish_ingredients (dish_id, ingredient_id, quantity) VALUES (%s, %s, %s)
        ON CONFLICT (dish_id, ingredient_id) DO UPDATE SET quantity = EXCLUDED.quantity
    """, (id, request.form["ingredient_id"], request.form["quantity"]))
    flash("Рецептуру оновлено", "success")
    return redirect(url_for("menu.dish_detail", id=id))


@bp.route("/dish/<int:id>/recipe/<int:ingredient_id>/delete", methods=["POST"])
@role_required("admin")
def recipe_delete(id, ingredient_id):
    execute("DELETE FROM dish_ingredients WHERE dish_id = %s AND ingredient_id = %s", (id, ingredient_id))
    flash("Інгредієнт прибрано з рецептури", "success")
    return redirect(url_for("menu.dish_detail", id=id))


@bp.route("/dish/<int:id>/toggle", methods=["POST"])
@role_required("admin", "cook", "barista")
def toggle(id):
    row = execute("UPDATE dishes SET is_available = NOT is_available WHERE dish_id = %s RETURNING name, is_available",
                  (id,))
    flash(f"«{row['name']}» тепер {'доступна' if row['is_available'] else 'недоступна (стоп-лист)'}", "success")
    return redirect(request.referrer or url_for("menu.menu"))
