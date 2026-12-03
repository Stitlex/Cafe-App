"""Автентифікація та розмежування доступу за ролями."""
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user

from .db import execute, query_one

bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Увійдіть, щоб продовжити"
login_manager.login_message_category = "warning"

ROLE_NAMES = {"admin": "Адміністратор", "waiter": "Офіціант", "cook": "Кухар", "barista": "Бариста"}

USER_SQL = """
    SELECT u.user_id, u.username, u.role, u.employee_id,
           e.last_name || ' ' || e.first_name AS full_name
    FROM users u
    JOIN employees e ON e.employee_id = u.employee_id
    WHERE u.is_active AND e.is_active
"""


class User(UserMixin):
    def __init__(self, row: dict):
        self.id = row["user_id"]
        self.username = row["username"]
        self.role = row["role"]
        self.employee_id = row["employee_id"]
        self.full_name = row["full_name"]

    @property
    def role_name(self) -> str:
        return ROLE_NAMES[self.role]

    def has_role(self, *roles) -> bool:
        return self.role in roles


@login_manager.user_loader
def load_user(user_id: str):
    row = query_one(USER_SQL + " AND u.user_id = %s", (int(user_id),))
    return User(row) if row else None


def role_required(*roles):
    """Декоратор: доступ лише для перелічених ролей."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        # Пароль перевіряється на боці СУБД: crypt() з розширення pgcrypto (bcrypt)
        row = query_one(USER_SQL + " AND u.username = %s AND u.password_hash = crypt(%s, u.password_hash)",
                        (username, password))
        if row:
            login_user(User(row), remember=bool(request.form.get("remember")))
            execute("UPDATE users SET last_login = now() WHERE user_id = %s", (row["user_id"],))
            next_url = request.args.get("next", "")
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("main.dashboard")
            return redirect(next_url)
        flash("Невірний логін або пароль", "danger")
    return render_template("login.html")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
