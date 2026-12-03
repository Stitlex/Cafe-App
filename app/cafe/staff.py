"""Персонал: облікові записи та графік змін."""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import role_required
from .db import DBError, execute, query

bp = Blueprint("staff", __name__, url_prefix="/staff")


# Облікові записи

@bp.route("/users")
@role_required("admin")
def users():
    rows = query("""
        SELECT u.user_id, u.username, u.role, u.is_active, u.last_login, concat_ws(' ', e.last_name, e.first_name, e.middle_name) AS full_name, p.name AS position
        FROM users u
        JOIN employees e ON e.employee_id = u.employee_id
        JOIN positions p ON p.position_id = e.position_id
        ORDER BY u.role, full_name
    """)
    free_employees = query("""
        SELECT e.employee_id, e.last_name || ' ' || e.first_name AS name, p.name AS position
        FROM employees e JOIN positions p ON p.position_id = e.position_id
        WHERE e.is_active AND NOT EXISTS (SELECT 1 FROM users u WHERE u.employee_id = e.employee_id)
        ORDER BY name
    """)
    return render_template("users.html", rows=rows, free_employees=free_employees)


def _check_password(pw: str):
    if len(pw) < 6:
        raise DBError("Пароль має містити щонайменше 6 символів")


@bp.route("/users/new", methods=["POST"])
@role_required("admin")
def user_new():
    _check_password(request.form["password"])
    # Пароль хешується в СУБД алгоритмом bcrypt (pgcrypto)
    execute("""INSERT INTO users (employee_id, username, password_hash, role)
               VALUES (%s, %s, crypt(%s, gen_salt('bf', 8)), %s)""",
            (request.form["employee_id"], request.form["username"].strip().lower(),
             request.form["password"], request.form["role"]))
    flash("Обліковий запис створено", "success")
    return redirect(url_for("staff.users"))


@bp.route("/users/<int:id>/update", methods=["POST"])
@role_required("admin")
def user_update(id):
    action = request.form["action"]
    if id == current_user.id and action in ("toggle", "role"):
        raise DBError("Не можна змінити роль або заблокувати власний обліковий запис")
    if action == "password":
        _check_password(request.form["password"])
        execute("UPDATE users SET password_hash = crypt(%s, gen_salt('bf', 8)) WHERE user_id = %s",
                (request.form["password"], id))
        flash("Пароль змінено", "success")
    elif action == "username":
        # Унікальність і формат логіна перевіряють обмеження usr_username_unq / usr_username_chk
        execute("UPDATE users SET username = %s WHERE user_id = %s",
                (request.form["username"].strip().lower(), id))
        flash("Логін змінено", "success")
    elif action == "toggle":
        execute("UPDATE users SET is_active = NOT is_active WHERE user_id = %s", (id,))
        flash("Статус облікового запису змінено", "success")
    elif action == "role":
        execute("UPDATE users SET role = %s WHERE user_id = %s", (request.form["role"], id))
        flash("Роль змінено", "success")
    else:
        abort(400)
    return redirect(url_for("staff.users"))


# Графік змін

@bp.route("/shifts")
@login_required
def shifts():
    try:
        start = date.fromisoformat(request.args.get("week", ""))
    except ValueError:
        start = date.today()
    start -= timedelta(days=start.weekday()) # понеділок
    end = start + timedelta(days=6)

    rows = query("""
        SELECT s.*, e.last_name || ' ' || left(e.first_name, 1) || '.' AS employee_name, p.name AS position,
               EXTRACT(EPOCH FROM (s.end_time - s.start_time)) / 3600 AS hours
        FROM shifts s
        JOIN employees e ON e.employee_id = s.employee_id
        JOIN positions p ON p.position_id = e.position_id
        WHERE s.shift_date BETWEEN %s AND %s
        ORDER BY s.shift_date, s.start_time, p.name, e.last_name
    """, (start, end))
    # На сторінці записи групуються в «слоти»: однакові день, назва і час
    days = [start + timedelta(days=i) for i in range(7)]
    by_day = {d: {} for d in days}
    for r in rows:
        key = (r["name"], r["start_time"], r["end_time"])
        by_day[r["shift_date"]].setdefault(key, []).append(r)
    employees = query("""SELECT e.employee_id, e.last_name || ' ' || e.first_name AS name, p.name AS position
                         FROM employees e JOIN positions p ON p.position_id = e.position_id
                         WHERE e.is_active ORDER BY p.name, name""")
    my_hours = sum(r["hours"] for r in rows if r["employee_id"] == current_user.employee_id)
    return render_template("shifts.html", by_day=by_day, start=start, end=end, employees=employees, my_hours=my_hours,
                           today=date.today(), prev_week=start - timedelta(days=7), next_week=start + timedelta(days=7))


@bp.route("/shifts/new", methods=["POST"])
@role_required("admin")
def shift_new():
    # EXCLUDE-обмеження shf_no_overlap не дасть поставити працівнику зміни, що перетинаються
    execute("""INSERT INTO shifts (employee_id, shift_date, start_time, end_time, name)
               VALUES (%s, %s, %s, %s, %s)""",
            (request.form["employee_id"], request.form["shift_date"], request.form["start_time"],
             request.form["end_time"], request.form["name"]))
    flash("Зміну додано", "success")
    return redirect(url_for("staff.shifts", week=request.form["shift_date"]))


@bp.route("/shifts/<int:id>/delete", methods=["POST"])
@role_required("admin")
def shift_delete(id):
    execute("DELETE FROM shifts WHERE shift_id = %s", (id,))
    flash("Зміну видалено", "success")
    return redirect(request.referrer or url_for("staff.shifts"))