from app.pricing import merge_quantities, price_line
from app.statuses import can_move


def test_no_discount_below_threshold():
    assert price_line(25000, 9) == (225000, 0, 225000)


def test_discount_starts_exactly_at_threshold():
    assert price_line(25000, 10) == (250000, 25000, 225000)


def test_discount_rounds_down_to_whole_cents():
    subtotal, discount, total = price_line(4999, 11)   # 54989 cents
    assert discount == 5498                            # 5498.9 rounded down
    assert total == subtotal - discount


def test_merge_quantities_combines_repeats():
    assert merge_quantities([(1, 2), (3, 1), (1, 3)]) == {1: 5, 3: 1}


def test_status_moves():
    assert can_move("pending", "paid")
    assert can_move("paid", "shipped")
    assert not can_move("pending", "shipped")
    assert not can_move("cancelled", "paid")
