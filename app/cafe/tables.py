"""Зал: стан столиків, бронювання, пошук вільних столиків."""
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import role_required
from .db import DBError, execute, query, query_one

bp = Blueprint("tables", __name__, url_prefix="/hall")


def period(day: str, time_from: str, time_to: str) -> tuple[str, str]:
    """Повертає початок і кінець проміжку. Якщо «до» не пізніше за «з» – кінець наступного дня
    (напр. 22:00–00:30)."""
    try:
        d = date.fromisoformat(day)
        t1 = datetime.strptime(time_from, "%H:%M").time()
        t2 = datetime.strptime(time_to, "%H:%M").time()
    except ValueError:
        raise DBError("Невірний формат дати або часу")
    if t1 == t2:
        raise DBError("Час початку і закінчення не можуть збігатися")
    start = datetime.combine(d, t1)
    end = datetime.combine(d + timedelta(days=1) if t2 < t1 else d, t2)
    return start.isoformat(sep=" "), end.isoformat(sep=" ")


@bp.route("/")
@role_required("admin", "waiter")
def hall():
    tables = query("""
        SELECT t.*,
               o.order_id, o.created_at AS order_since, o.waiter_name, o.total,
               r.reservation_id, r.guest_name, r.reserved_from, r.reserved_to,
               CASE WHEN NOT t.is_active THEN 'inactive'
                    WHEN o.order_id IS NOT NULL THEN 'busy'
                    WHEN r.reservation_id IS NOT NULL THEN 'reserved'
                    ELSE 'free' END AS state
        FROM cafe_tables t
        LEFT JOIN LATERAL (
            SELECT * FROM order_totals v
            WHERE v.table_number = t.table_number AND v.status = 'open'
            ORDER BY v.created_at LIMIT 1) o ON true
        LEFT JOIN LATERAL (
            SELECT * FROM reservations x
            WHERE x.table_id = t.table_id AND x.status = 'active'
              AND tstzrange(x.reserved_from, x.reserved_to) && tstzrange(now(), now() + interval '2 hours')
            ORDER BY x.reserved_from LIMIT 1) r ON true
        ORDER BY t.location, t.table_number
    """)
    by_location = {}
    for t in tables:
        by_location.setdefault(t["location"], []).append(t)
    return render_template("hall.html", by_location=by_location)


# Бронювання

@bp.route("/reservations")
@role_required("admin", "waiter")
def reservations():
    f = {
        "date_from": request.args.get("date_from", date.today().isoformat()),
        "date_to": request.args.get("date_to", (date.today() + timedelta(days=14)).isoformat()),
        "status": request.args.get("status", "active"),
        "q": request.args.get("q", "").strip(),
    }
    rows = query("""
        SELECT r.*, t.table_number, t.location, e.last_name || ' ' || e.first_name AS created_by_name
        FROM reservations r
        JOIN cafe_tables t ON t.table_id = r.table_id
        LEFT JOIN employees e ON e.employee_id = r.created_by
        WHERE r.reserved_from::date BETWEEN %(date_from)s AND %(date_to)s
          AND (%(status)s = '' OR r.status = %(status)s)
          AND (%(q)s = '' OR r.guest_name ILIKE '%%' || %(q)s || '%%' OR r.guest_phone LIKE '%%' || %(q)s || '%%')
        ORDER BY r.reserved_from
    """, f)
    return render_template("reservations.html", rows=rows, f=f)


def _reservation_params(form) -> dict:
    p = {k: form.get(k, "").strip() for k in
         ("table_id", "guest_name", "guest_phone", "guests_count", "date", "time_from", "time_to")}
    p["reserved_from"], p["reserved_to"] = period(p["date"], p["time_from"][:5], p["time_to"][:5])
    # Кількість гостей ≤ місць перевіряє тригер reservation_seats у БД
    return p


@bp.route("/reservations/new", methods=["GET", "POST"])
@bp.route("/reservations/<int:id>/edit", methods=["GET", "POST"])
@role_required("admin", "waiter")
def reservation_form(id=None):
    if request.method == "POST":
        p = _reservation_params(request.form)
        if id:
            execute("""
                UPDATE reservations SET table_id = %(table_id)s, guest_name = %(guest_name)s,
                       guest_phone = %(guest_phone)s, guests_count = %(guests_count)s,
                       reserved_from = %(reserved_from)s, reserved_to = %(reserved_to)s
                WHERE reservation_id = %(id)s
            """, {**p, "id": id})
            flash("Бронювання оновлено", "success")
        else:
            row = execute("""
                INSERT INTO reservations (table_id, guest_name, guest_phone, guests_count,
                                          reserved_from, reserved_to, created_by)
                VALUES (%(table_id)s, %(guest_name)s, %(guest_phone)s, %(guests_count)s,
                        %(reserved_from)s, %(reserved_to)s, %(emp)s)
                RETURNING reservation_id
            """, {**p, "emp": current_user.employee_id})
            flash(f"Бронювання №{row['reservation_id']} створено", "success")
        return redirect(url_for("tables.reservations", date_from=p["date"]))

    if id:
        r = query_one("SELECT * FROM reservations WHERE reservation_id = %s", (id,)) or abort(404)
        values = {"table_id": r["table_id"], "guest_name": r["guest_name"], "guest_phone": r["guest_phone"],
                  "guests_count": r["guests_count"], "date": r["reserved_from"].date().isoformat(),
                  "time_from": r["reserved_from"].strftime("%H:%M"), "time_to": r["reserved_to"].strftime("%H:%M")}
    else:
        values = {k: request.args.get(k, "") for k in ("table_id", "guests_count", "date", "time_from", "time_to")}
        values.setdefault("date", date.today().isoformat())
        values["date"] = values["date"] or date.today().isoformat()
    tables = query("SELECT * FROM cafe_tables WHERE is_active ORDER BY table_number")
    return render_template("reservation_form.html", values=values, tables=tables, id=id)


@bp.route("/reservations/<int:id>/status/<status>", methods=["POST"])
@role_required("admin", "waiter")
def reservation_status(id, status):
    if status not in ("completed", "cancelled"):
        abort(400)
    execute("UPDATE reservations SET status = %s WHERE reservation_id = %s AND status = 'active'", (status, id))
    flash("Статус бронювання змінено", "success")
    return redirect(request.referrer or url_for("tables.reservations"))


@bp.route("/free")
@role_required("admin", "waiter")
def free_tables():
    now = datetime.now()
    f = {
        "date": request.args.get("date", date.today().isoformat()),
        "time_from": request.args.get("time_from", f"{(now.hour + 1) % 24:02d}:00"),
        "time_to": request.args.get("time_to", f"{(now.hour + 3) % 24:02d}:00"),
        "guests": request.args.get("guests", "2"),
    }
    rows, error = None, None
    if request.args:
        try:
            p_from, p_to = period(f["date"], f["time_from"][:5], f["time_to"][:5])
            rows = query("SELECT * FROM fn_free_tables(%s::timestamptz, %s::timestamptz, %s::int)",
                         (p_from, p_to, f["guests"]))
        except DBError as e:
            error = str(e)
    return render_template("free_tables.html", f=f, rows=rows, error=error)
