# language: Python, file: tests/test_ai_tools.py, target: Smart Inventory Pro — AI database tool tests
"""Tests for the read-only AI query layer: calculations and user isolation."""
import sqlite3

import pytest

from src import ai_tools, database
from src.ai_tools import ToolError
from src.auth import login_user, register_user
from src.inventory import add_product, add_supplier, list_products, record_purchase, record_sale


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "tools.db")
    database.init_db()
    yield


def make_user(name):
    ok, msg = register_user(name, "Password123")
    assert ok, msg
    return login_user(name, "Password123")


def first_product_id(user_id):
    return list_products(user_id)[0]["id"]


def test_stock_summary_counts_and_value():
    u = make_user("alice")
    add_product(u["id"], "Widget", "W-1", "Gear", 100, 10, 2)
    add_product(u["id"], "Gadget", "G-1", "Gear", 50, 0, 5)
    add_product(u["id"], "Doohickey", "D-1", "Tools", 20, 2, 5)
    s = ai_tools.stock_summary(u["id"])
    assert s["total_products"] == 3
    assert s["units_in_stock"] == 12
    assert s["inventory_value"] == 10 * 100 + 0 + 2 * 20
    assert s["out_of_stock_count"] == 1          # Gadget (0 units)
    assert s["low_stock_count"] == 2             # Gadget (0<=5) and Doohickey (2<=5)


def test_low_stock_excludes_healthy_products():
    u = make_user("alice")
    add_product(u["id"], "Healthy", "H-1", "Gear", 100, 50, 5)
    add_product(u["id"], "Critical", "C-1", "Gear", 100, 3, 8)
    result = ai_tools.list_low_stock(u["id"])
    names = [p["name"] for p in result["products"]]
    assert names == ["Critical"]
    assert result["products"][0]["suggested_reorder"] == 8 * 2 - 3


def test_restock_recommendations_cover_low_and_near_low():
    u = make_user("alice")
    add_product(u["id"], "Full", "F-1", "Gear", 10, 100, 5)
    add_product(u["id"], "Thin", "T-1", "Gear", 10, 4, 10)
    rec = ai_tools.restock_recommendations(u["id"])
    names = [r["name"] for r in rec["recommendations"]]
    assert "Thin" in names
    assert "Full" not in names          # 100 units is way above 2x minimum


def test_out_of_stock_only_zero_qty():
    u = make_user("alice")
    add_product(u["id"], "Gone", "Z-1", "Gear", 10, 0, 3)
    add_product(u["id"], "OneLeft", "O-1", "Gear", 10, 1, 3)
    result = ai_tools.list_out_of_stock(u["id"])
    assert [p["name"] for p in result["products"]] == ["Gone"]


def test_today_sales_totals_and_excludes_other_users():
    a = make_user("alice")
    b = make_user("bob")
    add_product(a["id"], "A-Item", "A-1", "Gear", 100, 10, 1)
    add_product(b["id"], "B-Item", "B-1", "Gear", 200, 10, 1)
    record_sale(a["id"], first_product_id(a["id"]), 3, 150)   # Rs. 450 for alice today
    record_sale(b["id"], first_product_id(b["id"]), 2, 250)   # Rs. 500 for bob — must not leak

    today_a = ai_tools.today_sales(a["id"])
    assert today_a["revenue"] == 3 * 150
    assert today_a["units_sold"] == 3
    assert today_a["transactions"] == 1
    assert all(t["name"] == "A-Item" for t in today_a["transactions_detail"])

    today_b = ai_tools.today_sales(b["id"])
    assert today_b["revenue"] == 2 * 250


def test_total_purchases_and_sales():
    u = make_user("alice")
    add_product(u["id"], "Stocked", "S-1", "Gear", 10, 0, 2)
    pid = first_product_id(u["id"])
    record_purchase(u["id"], pid, 5, 80)     # spend 400
    record_sale(u["id"], pid, 2, 120)        # revenue 240
    assert ai_tools.total_purchases(u["id"])["total_spend"] == 400
    assert ai_tools.total_purchases(u["id"])["units_purchased"] == 5
    assert ai_tools.total_sales(u["id"])["total_revenue"] == 240
    assert ai_tools.total_sales(u["id"])["units_sold"] == 2


def test_inventory_value_by_category():
    u = make_user("alice")
    add_product(u["id"], "A", "A-1", "Alpha", 10, 4, 1)
    add_product(u["id"], "B", "B-1", "Beta", 25, 2, 1)
    val = ai_tools.inventory_value(u["id"])
    assert val["total_value"] == 4 * 10 + 2 * 25
    cats = {c["category"]: c["value"] for c in val["by_category"]}
    assert cats == {"Alpha": 40, "Beta": 50}


def test_top_products_ranked_by_revenue():
    u = make_user("alice")
    add_product(u["id"], "Small", "SM-1", "Gear", 10, 20, 1)
    add_product(u["id"], "Big", "BG-1", "Gear", 10, 20, 1)
    products = {p["name"]: p["id"] for p in list_products(u["id"])}
    record_sale(u["id"], products["Small"], 10, 10)    # revenue 100
    record_sale(u["id"], products["Big"], 2, 300)      # revenue 600
    top = ai_tools.top_products(u["id"])
    assert [p["name"] for p in top["products"]] == ["Big", "Small"]
    assert top["products"][0]["revenue"] == 600


def test_supplier_summary_counts():
    a = make_user("alice")
    b = make_user("bob")
    add_supplier(a["id"], "Acme", "a@example.com", "111")
    add_supplier(a["id"], "Globex", "g@example.com", "222")
    add_supplier(b["id"], "Initech", "i@example.com", "333")
    sa = ai_tools.supplier_summary(a["id"])
    assert sa["supplier_count"] == 2
    assert {s["name"] for s in sa["suppliers"]} == {"Acme", "Globex"}
    assert ai_tools.supplier_summary(b["id"])["supplier_count"] == 1


def test_user_isolation_on_every_tool():
    """No tool may return another user's rows, whatever arguments arrive."""
    a = make_user("alice")
    b = make_user("bob")
    add_product(a["id"], "AliceSecret", "AS-1", "Gear", 10, 1, 50)   # alice is low stock
    add_product(b["id"], "BobSecret", "BS-1", "Gear", 10, 1, 50)     # bob is low stock
    add_supplier(b["id"], "BobSupplier", "bob@example.com", "")

    for name in ai_tools.tool_names():
        result = ai_tools.run_tool(name, a["id"], {"user_id": b["id"], "limit": 100})
        dumped = ai_tools.dump(result)
        assert "BobSecret" not in dumped, f"{name} leaked bob's product"
        assert "BobSupplier" not in dumped, f"{name} leaked bob's supplier"


def test_run_tool_rejects_unknown_names_and_ignores_model_user_id():
    u = make_user("alice")
    with pytest.raises(ToolError):
        ai_tools.run_tool("DROP TABLE products", u["id"])
    with pytest.raises(ToolError):
        ai_tools.run_tool("execute_sql", u["id"], {"sql": "SELECT 1"})
    # A model-supplied user_id argument is silently dropped, never honoured.
    result = ai_tools.run_tool("stock_summary", u["id"], {"user_id": 999999})
    assert result["total_products"] == 0


def test_connection_is_read_only():
    u = make_user("alice")
    con = ai_tools._connect()
    try:
        with pytest.raises(sqlite3.OperationalError):
            con.execute("INSERT INTO products(user_id,name,sku,category,unit_price,quantity,min_stock)"
                        " VALUES(?,?,?,?,?,?,?)", (u["id"], "Hacked", "H-1", "x", 1, 1, 1))
    finally:
        con.close()


def test_bad_arguments_never_crash_a_tool():
    u = make_user("alice")
    # A non-numeric limit falls back to the default instead of raising.
    result = ai_tools.run_tool("list_low_stock", u["id"], {"limit": "not-a-number", "bogus": 1})
    assert "products" in result
