import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import admin, orders, products

app = FastAPI(title="Joyful Knots API")

# Which websites may call this API from a browser. Comma-separated in .env.
allowed = os.environ.get("ALLOWED_ORIGINS", "http://127.0.0.1:5500")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed.split(",")],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(products.router)
app.include_router(orders.router)
app.include_router(admin.router)
