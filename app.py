from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import click
from flask import Flask, abort, current_app, flash, g, redirect, render_template, request, url_for


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(SECRET_KEY="local-development-key", DATABASE=str(Path(app.instance_path) / "stockroom.db"))
    if test_config:
        app.config.update(test_config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db:
            db.close()

    @app.get("/")
    def index():
        products = get_products()
        metrics = {
            "products": len(products),
            "units": sum(p["quantity"] for p in products),
            "low_stock": sum(p["quantity"] <= p["reorder_level"] for p in products),
            "value": sum(p["quantity"] * p["unit_cost"] for p in products),
        }
        return render_template("index.html", products=products, metrics=metrics)

    @app.post("/products")
    def add_product():
        sku = request.form.get("sku", "").strip().upper()
        name = request.form.get("name", "").strip()
        try:
            reorder = int(request.form.get("reorder_level", "0"))
            cost = float(request.form.get("unit_cost", "0"))
        except ValueError:
            reorder, cost = -1, -1
        if not sku or not name or reorder < 0 or cost < 0:
            flash("Enter a SKU, name, and non-negative numeric values.", "error")
            return redirect(url_for("index"))
        try:
            db = get_db()
            db.execute("INSERT INTO products (sku, name, reorder_level, unit_cost) VALUES (?, ?, ?, ?)", (sku, name, reorder, cost))
            db.commit()
        except sqlite3.IntegrityError:
            flash("That SKU already exists.", "error")
        return redirect(url_for("index"))

    @app.post("/products/<int:product_id>/adjust")
    def adjust(product_id):
        try:
            amount = int(request.form.get("amount", "0"))
        except ValueError:
            amount = 0
        note = request.form.get("note", "").strip()
        db = get_db()
        product = next((p for p in get_products() if p["id"] == product_id), None)
        if product is None:
            abort(404)
        if amount == 0 or product["quantity"] + amount < 0:
            flash("Adjustment must be non-zero and cannot make stock negative.", "error")
            return redirect(url_for("index"))
        db.execute("INSERT INTO transactions (product_id, amount, note, created_at) VALUES (?, ?, ?, ?)", (product_id, amount, note, datetime.now(timezone.utc).isoformat()))
        db.commit()
        return redirect(url_for("index"))

    @app.get("/history")
    def history():
        rows = get_db().execute("SELECT t.*, p.sku, p.name FROM transactions t JOIN products p ON p.id=t.product_id ORDER BY t.id DESC").fetchall()
        return render_template("history.html", transactions=rows)

    app.cli.command("init-db")(init_db)
    app.cli.command("seed")(seed_db)
    return app


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def init_db():
    get_db().executescript("""
        DROP TABLE IF EXISTS transactions; DROP TABLE IF EXISTS products;
        CREATE TABLE products (id INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL, reorder_level INTEGER NOT NULL CHECK(reorder_level >= 0), unit_cost REAL NOT NULL CHECK(unit_cost >= 0));
        CREATE TABLE transactions (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), amount INTEGER NOT NULL CHECK(amount != 0), note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
    """)
    get_db().commit(); click.echo("Initialized database.")


def seed_db():
    init_db(); db = get_db(); now = datetime.now(timezone.utc).isoformat()
    samples = [("CAB-USB-C", "USB-C Cable", 12, 8.5, 28), ("KEY-MECH", "Mechanical Keyboard", 4, 74, 7), ("CAM-HD", "HD Webcam", 5, 42, 3), ("HUB-7P", "Seven-Port Hub", 6, 31.5, 11)]
    for sku, name, reorder, cost, quantity in samples:
        cursor = db.execute("INSERT INTO products (sku,name,reorder_level,unit_cost) VALUES (?,?,?,?)", (sku,name,reorder,cost))
        db.execute("INSERT INTO transactions (product_id,amount,note,created_at) VALUES (?,?,?,?)", (cursor.lastrowid, quantity, "Opening balance", now))
    db.commit(); click.echo("Seeded sample inventory.")


def get_products():
    rows = get_db().execute("""SELECT p.*, COALESCE(SUM(t.amount),0) quantity FROM products p LEFT JOIN transactions t ON t.product_id=p.id GROUP BY p.id ORDER BY p.name""").fetchall()
    return [dict(row) for row in rows]


app = create_app()
