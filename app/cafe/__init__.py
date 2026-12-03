import os
from datetime import date, datetime
from decimal import Decimal

from flask import Flask, flash, redirect, render_template, request

from . import db
from .auth import ROLE_NAMES, login_manager

LABELS = {
    "order": {"open": ("Відкрите", "primary"), "paid": ("Оплачене", "success"), "cancelled": ("Скасоване", "secondary")},
    "item": {"waiting": ("Очікує", "secondary"), "cooking": ("Готується", "warning"),
             "ready": ("Готово", "info"), "served": ("Подано", "success")},
    "reservation": {"active": ("Активне", "primary"), "completed": ("Завершене", "success"),
                    "cancelled": ("Скасоване", "secondary")},
    "method": {"cash": ("Готівка", "success"), "card": ("Картка", "info")},
    "reason": {"order": ("Замовлення", "primary"), "spoilage": ("Псування", "danger"),
               "inventory": ("Інвентаризація", "warning")},
    "role": {k: (v, "dark") for k, v in ROLE_NAMES.items()},
    "bool": {True: ("Так", "success"), False: ("Ні", "secondary")},
    "low": {True: ("Мало", "danger"), False: ("Норма", "success")},
}


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret")
    db.init_pool(os.environ.get("DATABASE_URL", "postgresql://cafe_app:cafe_app_pass@localhost:5432/cafe"))

    login_manager.init_app(app)

    from . import auth, crud_pages, main, menu, orders, reports, staff, storage, tables
    for module in (auth, main, menu, tables, orders, storage, staff, reports):
        app.register_blueprint(module.bp)
    crud_pages.register(app)

    # Фільтри для шаблонів
    @app.template_filter("money")
    def money(value):
        if value is None:
            return "–"
        return f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",") + " ₴"

    @app.template_filter("num")
    def num(value):
        if value is None:
            return "–"
        s = f"{Decimal(value):,.3f}".rstrip("0").rstrip(".")
        return s.replace(",", " ").replace(".", ",")

    @app.template_filter("dt")
    def dt(value):
        if isinstance(value, datetime):
            return value.strftime("%d.%m.%Y %H:%M")
        if isinstance(value, date):
            return value.strftime("%d.%m.%Y")
        return value or "–"

    @app.template_filter("tm")
    def tm(value):
        return value.strftime("%H:%M") if value else "–"

    @app.template_filter("seats")
    def seats(n):
        # 1 місце, 2–4 місця, 5+ місць (з урахуванням 11–14)
        if n % 10 == 1 and n % 100 != 11:
            word = "місце"
        elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            word = "місця"
        else:
            word = "місць"
        return f"{n} {word}"

    @app.template_filter("badge")
    def badge(value, kind):
        text, color = LABELS[kind].get(value, (value, "light"))
        return f'<span class="badge text-bg-{color}">{text}</span>'

    @app.template_filter("label")
    def label(value, kind):
        return LABELS[kind].get(value, (value,))[0]

    @app.context_processor
    def inject_globals():
        return {"LABELS": LABELS, "today": date.today()}

    # Обробка помилок
    @app.errorhandler(db.DBError)
    def handle_db_error(e):
        flash(str(e), "danger")
        if request.method == "POST":
            return redirect(request.referrer or request.url)
        return render_template("error.html", code=500, message=str(e)), 500

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="Недостатньо прав для перегляду цієї сторінки"), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="Сторінку не знайдено"), 404

    return app
