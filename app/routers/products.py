from fastapi import APIRouter, Depends, HTTPException

from app.db import get_db

router = APIRouter(prefix="/products", tags=["products"])

COLUMNS = "id, name, category, price_cents, stock"


@router.get("")
def list_products(conn=Depends(get_db)):
    return conn.execute(
        f"SELECT {COLUMNS} FROM products WHERE active ORDER BY category, name"
    ).fetchall()


@router.get("/{product_id}")
def get_product(product_id: int, conn=Depends(get_db)):
    product = conn.execute(
        f"SELECT {COLUMNS} FROM products WHERE id = %s AND active", (product_id,)
    ).fetchone()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
    return product
