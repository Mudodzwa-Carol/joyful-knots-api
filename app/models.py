from typing import Literal

from pydantic import BaseModel, EmailStr, Field

MAX_QUANTITY_PER_LINE = 200   # biggest bulk order you accept per product
OrderStatus = Literal["pending", "paid", "shipped", "delivered", "cancelled"]


class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=MAX_QUANTITY_PER_LINE)


class OrderCreate(BaseModel):
    # Notice: no price anywhere. The server looks prices up itself.
    customer_name: str = Field(min_length=1, max_length=100)
    customer_email: EmailStr
    customer_phone: str | None = Field(default=None, max_length=20)
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)


class StatusChange(BaseModel):
    status: OrderStatus


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)
