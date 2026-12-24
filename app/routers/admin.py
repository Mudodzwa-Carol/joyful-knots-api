from fastapi import APIRouter, Depends, HTTPException

from app.auth import create_token, get_current_admin, password_hash
from app.db import get_db
from app.models import LoginIn, OrderStatus, StatusChange
from app.orders_repo import ORDER_COLUMNS, fetch_order
from app.rate_limit import limit_login
from app.statuses import can_move

router = APIRouter(tags=["admin"])


@router.post("/auth/login", dependencies=[Depends(limit_login)])
def login(body: LoginIn, conn=Depends(get_db)):
    admin = conn.execute(
        "SELECT id, password_hash FROM admins WHERE email = %s", (body.email,)
    ).fetchone()
    # Same message whether the email or the password is wrong, so nobody
    # can use this endpoint to find out which emails have accounts.
    if admin is None or not password_hash.verify(body.password, admin["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return {"access_token": create_token(admin["id"]), "token_type": "bearer"}


@router.get("/admin/orders")
def list_orders(
    status: OrderStatus | None = None,
    admin_id: int = Depends(get_current_admin),
    conn=Depends(get_db),
):
    if status is None:
        return conn.execute(
            f"SELECT {ORDER_COLUMNS} FROM orders ORDER BY created_at DESC"
        ).fetchall()
    return conn.execute(
        f"SELECT {ORDER_COLUMNS} FROM orders WHERE status = %s ORDER BY created_at DESC",
        (status,),
    ).fetchall()


@router.get("/admin/orders/{order_id}")
def get_order(order_id: int, admin_id: int = Depends(get_current_admin), conn=Depends(get_db)):
    order = fetch_order(conn, "id", order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/admin/orders/{order_id}/status")
def change_status(
    order_id: int,
    body: StatusChange,
    admin_id: int = Depends(get_current_admin),
    conn=Depends(get_db),
):
    order = conn.execute(
        "SELECT status FROM orders WHERE id = %s FOR UPDATE", (order_id,)
    ).fetchone()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if not can_move(order["status"], body.status):
        raise HTTPException(
            status_code=409,
            detail=f"Can't change an order from '{order['status']}' to '{body.status}'",
        )

    if body.status == "cancelled":   # put the items back on the shelf
        conn.execute(
            """UPDATE products p SET stock = p.stock + oi.quantity
               FROM order_items oi
               WHERE oi.order_id = %s AND oi.product_id = p.id""",
            (order_id,),
        )

    conn.execute(
        "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s",
        (body.status, order_id),
    )
    return fetch_order(conn, "id", order_id)
