"""Which status changes are allowed. A small 'state machine'."""

ALLOWED_NEXT = {
    "pending":   {"paid", "cancelled"},
    "paid":      {"shipped"},
    "shipped":   {"delivered"},
    "delivered": set(),   # final
    "cancelled": set(),   # final
}


def can_move(current, new):
    return new in ALLOWED_NEXT.get(current, set())
