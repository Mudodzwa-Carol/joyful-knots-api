"""SQL for orders, kept in one place so the routers stay short."""

ORDER_COLUMNS = """id, reference, customer_name, customer_email, customer_phone,
                   subtotal_cents, discount_cents, total_cents, status,
                   created_at, updated_at"""


def fetch_items(conn, order_id):
    return conn.execute(
        """SELECT oi.product_id, p.name, oi.quantity, oi.unit_price_cents,
                  oi.discount_cents, oi.line_total_cents
           FROM order_items oi
           JOIN products p ON p.id = oi.product_id
           WHERE oi.order_id = %s
           ORDER BY oi.product_id""",
        (order_id,),
    ).fetchall()


def fetch_order(conn, where_sql, value):
    """where_sql is written by us in code (never by a user), value is sent safely with %s."""
    order = conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE {where_sql} = %s", (value,)
    ).fetchone()
    if order is not None:
        order["items"] = fetch_items(conn, order["id"])
    return order
