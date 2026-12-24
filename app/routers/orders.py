import hashlib
import json
import secrets

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Response

from app.db import get_db
from app.models import OrderCreate
from app.orders_repo import fetch_order
from app.pricing import merge_quantities, price_line
from app.rate_limit import limit_lookup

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


def request_fingerprint(order, quantities):
    """A short code that changes if anything about the order changes.

    Repeated products are merged and sorted first, so the same order written
    in a different order of lines still gets the same fingerprint.
    """
    canonical = json.dumps(
        {
            "name": order.customer_name,
            "email": order.customer_email,
            "phone": order.customer_phone,
            "items": sorted(quantities.items()),
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def replay(conn, idempotency_key, fingerprint, response):
    """Handle a key we've seen before: same order -> return it, different order -> 409."""
    first = conn.execute(
        "SELECT id, request_hash FROM orders WHERE idempotency_key = %s", (idempotency_key,)
    ).fetchone()
    if first is None:
        return None
    if first["request_hash"] != fingerprint:
        raise HTTPException(
            status_code=409,
            detail="This Idempotency-Key was already used for a different order. "
                   "Use a new key for a new order.",
        )
    response.status_code = 200
    return public_view(fetch_order(conn, "id", first["id"]))


@router.post("", status_code=201)
def create_order(
    order: OrderCreate,
    response: Response,
    idempotency_key: str = Header(min_length=8, max_length=100),
    conn=Depends(get_db),
):
    quantities = merge_quantities((i.product_id, i.quantity) for i in order.items)
    fingerprint = request_fingerprint(order, quantities)

    # 1. Seen this key before? If it's the same order, it's a retry: return the
    #    first order and create nothing. If it's a different order, refuse it.
    earlier = replay(conn, idempotency_key, fingerprint, response)
    if earlier:
        return earlier

    # 2. Look up real prices and check stock. FOR UPDATE locks these rows
    #    until we finish, so two people can't buy the last item at once.
    #    Rows are locked in product-ID order, so two orders can't deadlock.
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
            """INSERT INTO orders (reference, idempotency_key, request_hash, customer_name,
                                   customer_email, customer_phone, subtotal_cents,
                                   discount_cents, total_cents)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (reference, idempotency_key, fingerprint, order.customer_name, order.customer_email,
             order.customer_phone, subtotal, discount, total),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        # Two identical requests arrived at the same instant and the other one won.
        conn.rollback()
        return replay(conn, idempotency_key, fingerprint, response)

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


@router.get("/{reference}", dependencies=[Depends(limit_lookup)])
def get_order_by_reference(reference: str, conn=Depends(get_db)):
    order = fetch_order(conn, "reference", reference)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return public_view(order)
