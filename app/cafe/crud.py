"""Універсальний CRUD для довідникових таблиць.

Для кожної таблиці достатньо описати поля форми та колонки списку (див. crud_pages.py),
а маршрути «список / додати / редагувати / видалити» створюються автоматично.
SQL будується через psycopg.sql (Identifier), тому назви таблиць і полів екрануються,
а значення завжди передаються параметрами.
"""
from dataclasses import dataclass, field

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from psycopg import sql

from .db import execute, query, query_one


@dataclass
class Field:
    name: str
    label: str
    type: str = "text" # text | textarea | number | date | time | select | checkbox | email | tel
    required: bool = True
    options_sql: str | None = None # SELECT value, label ...
    options: list | None = None # [(value, label), ...]
    step: str | None = None
    min: str | None = None
    help: str | None = None


@dataclass
class Column:
    key: str
    label: str
    fmt: str | None = None # money | num | dt | badge:<kind>


@dataclass
class Crud:
    name: str # частина URL: /manage/<name>
    title: str # заголовок списку
    title_one: str # назва одного запису (для форм)
    table: str
    pk: str
    fields: list[Field]
    columns: list[Column]
    list_sql: str # SELECT для списку (обов'язково містить pk)
    order_by: str = "1"
    search: str | None = None # умова пошуку, напр. "name ILIKE %(like)s"
    roles_view: tuple = ("admin",)
    roles_edit: tuple = ("admin",)
    icon: str = "table"
    detail_endpoint: str | None = None
    filters: list = field(default_factory=list)


REGISTRY: dict[str, Crud] = {}
bp = Blueprint("crud", __name__, url_prefix="/manage")


def _get(name: str, edit: bool = False) -> Crud:
    cfg = REGISTRY.get(name) or abort(404)
    if current_user.role not in (cfg.roles_edit if edit else cfg.roles_view):
        abort(403)
    return cfg


def _options(cfg: Crud) -> dict:
    result = {}
    for f in cfg.fields:
        if f.type == "select":
            result[f.name] = f.options or [(r["value"], r["label"]) for r in query(f.options_sql)]
    return result


def _form_values(cfg: Crud) -> dict:
    values = {}
    for f in cfg.fields:
        if f.type == "checkbox":
            values[f.name] = request.form.get(f.name) == "on"
        else:
            v = request.form.get(f.name, "").strip()
            values[f.name] = v if v != "" else None
    return values


@bp.route("/<name>")
@login_required
def list_view(name):
    cfg = _get(name)
    q = request.args.get("q", "").strip()
    where = sql.SQL("")
    params = {"q": q, "like": f"%{q}%"}
    if q and cfg.search:
        where = sql.SQL(" WHERE ") + sql.SQL(cfg.search)
    stmt = sql.SQL("SELECT * FROM ({}) t{} ORDER BY {}").format(
        sql.SQL(cfg.list_sql), where, sql.SQL(cfg.order_by))
    rows = query(stmt, params)
    can_edit = current_user.role in cfg.roles_edit
    return render_template("crud_list.html", cfg=cfg, rows=rows, q=q, can_edit=can_edit)


@bp.route("/<name>/new", methods=["GET", "POST"])
@login_required
def create(name):
    cfg = _get(name, edit=True)
    values = {}
    if request.method == "POST":
        values = _form_values(cfg)
        cols = [f.name for f in cfg.fields]
        stmt = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
            sql.Identifier(cfg.table),
            sql.SQL(", ").join(map(sql.Identifier, cols)),
            sql.SQL(", ").join(sql.Placeholder() * len(cols)))
        execute(stmt, [values[c] for c in cols])
        flash(f"{cfg.title_one}: запис додано", "success")
        return redirect(url_for("crud.list_view", name=name))
    return render_template("crud_form.html", cfg=cfg, values=values, options=_options(cfg), is_new=True)


@bp.route("/<name>/<int:pk>/edit", methods=["GET", "POST"])
@login_required
def edit(name, pk):
    cfg = _get(name, edit=True)
    row = query_one(sql.SQL("SELECT * FROM {} WHERE {} = %s").format(
        sql.Identifier(cfg.table), sql.Identifier(cfg.pk)), (pk,)) or abort(404)
    if request.method == "POST":
        values = _form_values(cfg)
        stmt = sql.SQL("UPDATE {} SET {} WHERE {} = %s").format(
            sql.Identifier(cfg.table),
            sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(f.name)) for f in cfg.fields),
            sql.Identifier(cfg.pk))
        execute(stmt, [values[f.name] for f in cfg.fields] + [pk])
        flash(f"{cfg.title_one}: зміни збережено", "success")
        return redirect(url_for("crud.list_view", name=name))
    return render_template("crud_form.html", cfg=cfg, values=row, options=_options(cfg), is_new=False, pk=pk)


@bp.route("/<name>/<int:pk>/delete", methods=["POST"])
@login_required
def delete(name, pk):
    cfg = _get(name, edit=True)
    execute(sql.SQL("DELETE FROM {} WHERE {} = %s").format(
        sql.Identifier(cfg.table), sql.Identifier(cfg.pk)), (pk,))
    flash(f"{cfg.title_one}: запис видалено", "success")
    return redirect(url_for("crud.list_view", name=name))
