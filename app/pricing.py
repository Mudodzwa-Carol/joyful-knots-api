"""Money maths. Pure functions only: numbers in, numbers out, no database.

All amounts are whole cents (R250.00 is 25000) so nothing gets rounded wrongly.
"""

BULK_THRESHOLD = 10        # buy this many of one product...
BULK_DISCOUNT_PERCENT = 10  # ...and that line gets this much off


def price_line(unit_price_cents, quantity):
    """Return (subtotal, discount, total) for one product line.

    The discount is rounded DOWN to a whole cent, so the shop never
    gives away more than 10%.
    """
    subtotal = unit_price_cents * quantity
    discount = 0
    if quantity >= BULK_THRESHOLD:
        discount = subtotal * BULK_DISCOUNT_PERCENT // 100
    return subtotal, discount, subtotal - discount


def merge_quantities(items):
    """Combine repeated products: [(1, 2), (1, 3)] becomes {1: 5}.

    Without this, the same product twice in one order would break the
    order_items primary key and crash with a 500.
    """
    merged = {}
    for product_id, quantity in items:
        merged[product_id] = merged.get(product_id, 0) + quantity
    return merged
