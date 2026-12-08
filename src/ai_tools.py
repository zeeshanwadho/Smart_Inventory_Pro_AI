# language: Python, file: src/ai_tools.py, target: Smart Inventory Pro (Streamlit + SQLite), Python 3.10+
"""Read-only, user-scoped inventory query layer for the AI Assistant.

Design rules (security contract):
- Every function takes an explicit ``user_id`` first and every SQL statement is
  parameterised — no SQL text is ever built from model output, so the AI layer
  cannot execute arbitrary SQL.
- Queries run on a read-only SQLite connection (URI ``mode=ro``), so the
  assistant physically cannot modify inventory records.
- Results are plain JSON-serialisable dicts/lists, ready to hand to the model.
- ``database.DB_PATH`` is resolved at call time so tests can repoint the
  database without touching this module.
"""
import inspect
import json
import sqlite3
from pathlib import Path

from src import database


class ToolError(Exception):
    """Raised when a tool name or argument fails validation."""


def _connect():
    """Open the live database in read-only mode (fails if the file is absent)."""
    db_path = Path(database.DB_PATH)
    if not db_path.exists():
        raise ToolError("Inventory database not found.")
    # as_uri() handles Windows drive letters and spaces (file:///D:/manual%20websites/...)
    con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _rows(cursor):
    return [dict(r) for r in cursor.fetchall()]


def _one(cursor):
    row = cursor.fetchone()
    return dict(row) if row else {}


def _num(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------- #
# Core inventory reads — all scoped to a single authenticated user
# --------------------------------------------------------------------------- #

def stock_summary(user_id):
    """Totals, valuation, low-stock and out-of-stock counts for one user."""
    with _connect() as con:
        row = _one(con.execute(
            """SELECT COUNT(*)                              AS total_products,
                      COALESCE(SUM(quantity), 0)            AS units_in_stock,
                      COALESCE(SUM(quantity * unit_price),0) AS inventory_value,
                      SUM(CASE WHEN quantity <= min_stock THEN 1 ELSE 0 END) AS low_stock_count,
                      SUM(CASE WHEN quantity = 0 THEN 1 ELSE 0 END)          AS out_of_stock_count
               FROM products WHERE user_id = ?""", (user_id,)))
    row["low_stock_count"] = _num(row.get("low_stock_count"))
    row["out_of_stock_count"] = _num(row.get("out_of_stock_count"))
    return row


def list_low_stock(user_id, limit=20):
    """Products at or below their minimum stock level, most critical first."""
    limit = max(1, min(_num(limit, 20), 100))
    with _connect() as con:
        rows = _rows(con.execute(
            """SELECT name, sku, category, quantity, min_stock,
                      (min_stock * 2 - quantity) AS suggested_reorder
               FROM products
               WHERE user_id = ? AND quantity <= min_stock
               ORDER BY quantity ASC, name ASC LIMIT ?""", (user_id, limit)))
    return {"count": len(rows), "products": rows}


def list_out_of_stock(user_id, limit=50):
    """Products with zero units on hand."""
    limit = max(1, min(_num(limit, 50), 100))
    with _connect() as con:
        rows = _rows(con.execute(
            """SELECT name, sku, category, min_stock
               FROM products WHERE user_id = ? AND quantity = 0
               ORDER BY name ASC LIMIT ?""", (user_id, limit)))
    return {"count": len(rows), "products": rows}


def today_sales(user_id):
    """Today's recorded sales (per product + money total).

    ``created_at`` is stored as UTC CURRENT_TIMESTAMP, so ``date('now')`` is
    the same clock the existing dashboard uses for its month boundary.
    """
    with _connect() as con:
        totals = _one(con.execute(
            """SELECT COALESCE(SUM(quantity * unit_price), 0) AS revenue,
                      COALESCE(SUM(quantity), 0)              AS units_sold,
                      COUNT(*)                                AS transactions
               FROM movements
               WHERE user_id = ? AND movement_type = 'SALE'
                 AND date(created_at) = date('now')""", (user_id,)))
        rows = _rows(con.execute(
            """SELECT p.name, p.sku, m.quantity, m.unit_price,
                      m.quantity * m.unit_price AS line_total, m.reference, m.created_at
               FROM movements m JOIN products p ON p.id = m.product_id
               WHERE m.user_id = ? AND m.movement_type = 'SALE'
                 AND date(m.created_at) = date('now')
               ORDER BY m.created_at DESC""", (user_id,)))
    return {"date": "today (UTC)", **totals, "transactions_detail": rows}


def total_purchases(user_id):
    """All-time purchase spend and unit counts."""
    with _connect() as con:
        row = _one(con.execute(
            """SELECT COALESCE(SUM(quantity * unit_price), 0) AS total_spend,
                      COALESCE(SUM(quantity), 0)              AS units_purchased,
                      COUNT(*)                                AS purchase_lines
               FROM movements WHERE user_id = ? AND movement_type = 'PURCHASE'""",
            (user_id,)))
    return row


def total_sales(user_id):
    """All-time sales revenue and unit counts."""
    with _connect() as con:
        row = _one(con.execute(
            """SELECT COALESCE(SUM(quantity * unit_price), 0) AS total_revenue,
                      COALESCE(SUM(quantity), 0)              AS units_sold,
                      COUNT(*)                                AS sale_lines
               FROM movements WHERE user_id = ? AND movement_type = 'SALE'""",
            (user_id,)))
    return row


def sales_summary(user_id):
    """Month-to-date and all-time sales/purchase totals plus a monthly series."""
    with _connect() as con:
        month = _one(con.execute(
            """SELECT COALESCE(SUM(CASE WHEN movement_type='SALE'
                      THEN quantity*unit_price ELSE 0 END), 0) AS sales_this_month,
                      COALESCE(SUM(CASE WHEN movement_type='PURCHASE'
                      THEN quantity*unit_price ELSE 0 END), 0) AS purchases_this_month
               FROM movements
               WHERE user_id = ? AND date(created_at) >= date('now','start of month')""",
            (user_id,)))
        alltime = _one(con.execute(
            """SELECT COALESCE(SUM(CASE WHEN movement_type='SALE'
                      THEN quantity*unit_price ELSE 0 END), 0) AS sales_all_time,
                      COALESCE(SUM(CASE WHEN movement_type='PURCHASE'
                      THEN quantity*unit_price ELSE 0 END), 0) AS purchases_all_time
               FROM movements WHERE user_id = ?""", (user_id,)))
        monthly = _rows(con.execute(
            """SELECT strftime('%Y-%m', created_at) AS month,
                      SUM(quantity * unit_price)   AS revenue
               FROM movements WHERE user_id = ? AND movement_type = 'SALE'
               GROUP BY month ORDER BY month DESC LIMIT 12""", (user_id,)))
    return {**month, **alltime, "monthly_revenue": monthly}


def supplier_summary(user_id):
    """Supplier count and directory for one user."""
    with _connect() as con:
        count = _one(con.execute(
            "SELECT COUNT(*) AS supplier_count FROM suppliers WHERE user_id = ?",
            (user_id,)))["supplier_count"]
        rows = _rows(con.execute(
            """SELECT name, email, phone FROM suppliers
               WHERE user_id = ? ORDER BY name ASC LIMIT 50""", (user_id,)))
    return {"supplier_count": _num(count), "suppliers": rows}


def inventory_value(user_id):
    """Total stock valuation split by category."""
    with _connect() as con:
        total = _one(con.execute(
            """SELECT COALESCE(SUM(quantity * unit_price), 0) AS total_value,
                      COALESCE(SUM(quantity), 0)              AS units
               FROM products WHERE user_id = ?""", (user_id,)))
        by_category = _rows(con.execute(
            """SELECT category,
                      SUM(quantity * unit_price) AS value,
                      SUM(quantity)              AS units
               FROM products WHERE user_id = ?
               GROUP BY category ORDER BY value DESC""", (user_id,)))
    return {**total, "by_category": by_category}


def top_products(user_id, limit=5):
    """Best-selling products by revenue (all-time sales movements)."""
    limit = max(1, min(_num(limit, 5), 20))
    with _connect() as con:
        rows = _rows(con.execute(
            """SELECT p.name, p.sku,
                      SUM(m.quantity)                    AS units_sold,
                      SUM(m.quantity * m.unit_price)     AS revenue
               FROM movements m JOIN products p ON p.id = m.product_id
               WHERE m.user_id = ? AND m.movement_type = 'SALE'
               GROUP BY m.product_id
               ORDER BY revenue DESC, units_sold DESC
               LIMIT ?""", (user_id, limit)))
    return {"products": rows}


def restock_recommendations(user_id, limit=20):
    """Low-stock products with a suggested reorder quantity (min_stock x 2)."""
    limit = max(1, min(_num(limit, 20), 100))
    with _connect() as con:
        rows = _rows(con.execute(
            """SELECT name, sku, quantity, min_stock,
                      MAX(0, min_stock * 2 - quantity) AS suggested_reorder,
                      min_stock * 2 - quantity         AS units_below_target
               FROM products
               WHERE user_id = ? AND quantity < min_stock * 2
               ORDER BY (min_stock * 2 - quantity) DESC, name ASC
               LIMIT ?""", (user_id, limit)))
    return {"count": len(rows), "recommendations": rows}


def performance_summary(user_id):
    """One-call inventory performance digest for the assistant."""
    return {
        "stock": stock_summary(user_id),
        "purchases": total_purchases(user_id),
        "sales": total_sales(user_id),
        "sales_summary": sales_summary(user_id),
        "suppliers": supplier_summary(user_id),
        "top_products": top_products(user_id),
        "restock": restock_recommendations(user_id),
    }


# --------------------------------------------------------------------------- #
# Whitelist dispatcher — the only entry point the model can reach
# --------------------------------------------------------------------------- #

TOOL_FUNCTIONS = {
    "stock_summary": stock_summary,
    "list_low_stock": list_low_stock,
    "list_out_of_stock": list_out_of_stock,
    "today_sales": today_sales,
    "total_purchases": total_purchases,
    "total_sales": total_sales,
    "sales_summary": sales_summary,
    "supplier_summary": supplier_summary,
    "inventory_value": inventory_value,
    "top_products": top_products,
    "restock_recommendations": restock_recommendations,
    "performance_summary": performance_summary,
}


def run_tool(name, user_id, arguments=None):
    """Execute a whitelisted read tool for ``user_id``.

    Unknown names raise :class:`ToolError`; unknown/extra arguments are
    dropped; ``user_id`` always comes from the authenticated session, never
    from model-supplied arguments.
    """
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        raise ToolError(f"Unknown tool: {name}")
    supplied = dict(arguments or {})
    if not isinstance(supplied, dict):
        raise ToolError("Tool arguments must be an object.")
    allowed = [p for p in inspect.signature(fn).parameters if p != "user_id"]
    kwargs = {k: supplied[k] for k in allowed if k in supplied}
    try:
        return fn(user_id, **kwargs)
    except ToolError:
        raise
    except (TypeError, ValueError) as exc:
        raise ToolError(f"Invalid arguments for {name}: {exc}") from exc


def tool_names():
    return sorted(TOOL_FUNCTIONS)


def dump(result):
    """JSON-serialisable rendering of a tool result (for the model context)."""
    return json.dumps(result, default=str, ensure_ascii=False)
