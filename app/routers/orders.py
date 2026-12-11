import secrets

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Response

from app.db import get_db
from app.models import OrderCreate
from app.orders_repo import fetch_order
from app.pricing import merge_quantities, price_line

router = APIRouter(prefix="/orders", tags=["orders"])


def public_view(order):
    """What a customer may see. No email or phone, in case the reference leaks."""
    return {
        "reference": order["reference"],
        "status": order["status"],
        "subtotal_cents": order["subtotal_cents"],
        "discount_cents": order["discount_cents"],
        "total_cents": order["total_cents"],
        "created_at": order["created_at"],
        "items": order["items"],
    }


@router.post("", status_code=201)
def create_order(
    order: OrderCreate,
    response: Response,
    idempotency_key: str = Header(min_length=8, max_length=100),
    conn=Depends(get_db),
):
    # 1. Seen this key before? Then it's a retry: return the first order, create nothing.
    existing = fetch_order(conn, "idempotency_key", idempotency_key)
    if existing:
        response.status_code = 200
        return public_view(existing)

    # 2. Look up real prices and check stock. FOR UPDATE locks these rows
    #    until we finish, so two people can't buy the last item at once.
    quantities = merge_quantities((i.product_id, i.quantity) for i in order.items)
    lines = []
    for product_id, quantity in sorted(quantities.items()):
        product = conn.execute(
            "SELECT price_cents, stock FROM products WHERE id = %s AND active FOR UPDATE",
            (product_id,),
        ).fetchone()
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
        if product["stock"] < quantity:
            raise HTTPException(
                status_code=409,
                detail=f"Only {product['stock']} left of product {product_id}",
            )
        subtotal, discount, total = price_line(product["price_cents"], quantity)
        lines.append((product_id, quantity, product["price_cents"], subtotal, discount, total))

    subtotal = sum(line[3] for line in lines)
    discount = sum(line[4] for line in lines)
    total = sum(line[5] for line in lines)
    reference = "JK-" + secrets.token_hex(6).upper()   # hard to guess, unlike 1, 2, 3...

    # 3. Save the order and its lines, and reduce stock. All in one transaction.
    try:
        new = conn.execute(
            """INSERT INTO orders (reference, idempotency_key, customer_name, customer_email,
                                   customer_phone, subtotal_cents, discount_cents, total_cents)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (reference, idempotency_key, order.customer_name, order.customer_email,
             order.customer_phone, subtotal, discount, total),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        # Two identical requests arrived at the same instant and the other one won.
        conn.rollback()
        response.status_code = 200
        return public_view(fetch_order(conn, "idempotency_key", idempotency_key))

    for product_id, quantity, unit_price, line_sub, line_disc, line_total in lines:
        conn.execute(
            """INSERT INTO order_items (order_id, product_id, quantity, unit_price_cents,
                                        discount_cents, line_total_cents)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (new["id"], product_id, quantity, unit_price, line_disc, line_total),
        )
        conn.execute(
            "UPDATE products SET stock = stock - %s WHERE id = %s", (quantity, product_id)
        )

    return public_view(fetch_order(conn, "id", new["id"]))


@router.get("/{reference}")
def get_order_by_reference(reference: str, conn=Depends(get_db)):
    order = fetch_order(conn, "reference", reference)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return public_view(order)
