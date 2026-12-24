def test_valid_order(client, place_order):
    r = place_order([{"product_id": 1, "quantity": 2}, {"product_id": 4, "quantity": 1}])
    assert r.status_code == 201
    body = r.json()
    assert body["total_cents"] == 2 * 25000 + 4500
    assert body["reference"].startswith("JK-")
    assert body["status"] == "pending"
    assert "customer_email" not in body          # private details stay private
    assert client.get("/products/1").json()["stock"] == 18


def test_empty_order_is_422(place_order):
    assert place_order([]).status_code == 422


def test_zero_quantity_is_422(place_order):
    assert place_order([{"product_id": 1, "quantity": 0}]).status_code == 422


def test_missing_idempotency_key_is_422(client):
    body = {"customer_name": "A", "customer_email": "a@example.com",
            "items": [{"product_id": 1, "quantity": 1}]}
    assert client.post("/orders", json=body).status_code == 422


def test_unknown_product_is_404_and_saves_nothing(client, place_order):
    r = place_order([{"product_id": 1, "quantity": 1}, {"product_id": 999, "quantity": 1}])
    assert r.status_code == 404
    assert client.get("/products/1").json()["stock"] == 20   # rolled back


def test_not_enough_stock_is_409(place_order):
    r = place_order([{"product_id": 6, "quantity": 11}])     # only 10 bags
    assert r.status_code == 409


def test_bulk_discount_applies(place_order):
    r = place_order([{"product_id": 4, "quantity": 10}])
    assert r.json()["discount_cents"] == 4500                # 10% of 45000


def test_price_cannot_be_faked(place_order):
    r = place_order([{"product_id": 1, "quantity": 1, "price_cents": 1}])
    assert r.json()["total_cents"] == 25000


def test_same_key_creates_one_order(client, place_order):
    first = place_order([{"product_id": 1, "quantity": 1}], key="same-key-123")
    second = place_order([{"product_id": 1, "quantity": 1}], key="same-key-123")
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["reference"] == second.json()["reference"]
    assert client.get("/products/1").json()["stock"] == 19   # only taken once


def test_repeated_product_is_merged(place_order):
    r = place_order([{"product_id": 4, "quantity": 5}, {"product_id": 4, "quantity": 5}])
    assert r.status_code == 201
    assert r.json()["items"][0]["quantity"] == 10


def test_customer_can_look_up_order(client, place_order):
    ref = place_order([{"product_id": 1, "quantity": 1}]).json()["reference"]
    assert client.get(f"/orders/{ref}").status_code == 200
    assert client.get("/orders/JK-NOTREAL").status_code == 404


def test_same_key_different_order_is_409(client, place_order):
    first = place_order([{"product_id": 1, "quantity": 1}], key="shared-key-1")
    second = place_order([{"product_id": 1, "quantity": 5}], key="shared-key-1")
    assert first.status_code == 201
    assert second.status_code == 409
    assert client.get("/products/1").json()["stock"] == 19   # second order changed nothing


def test_same_order_with_lines_reordered_is_still_a_retry(place_order):
    first = place_order([{"product_id": 1, "quantity": 1}, {"product_id": 4, "quantity": 2}],
                        key="shared-key-2")
    second = place_order([{"product_id": 4, "quantity": 2}, {"product_id": 1, "quantity": 1}],
                         key="shared-key-2")
    assert second.status_code == 200
    assert first.json()["reference"] == second.json()["reference"]
