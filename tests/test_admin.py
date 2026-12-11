from tests.conftest import ADMIN_EMAIL


def test_wrong_password_is_401(client):
    r = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "nope"})
    assert r.status_code == 401


def test_unknown_email_gets_same_message(client):
    a = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "nope"})
    b = client.post("/auth/login", json={"email": "nobody@example.com", "password": "nope"})
    assert a.json() == b.json()


def test_admin_routes_need_a_token(client):
    assert client.get("/admin/orders").status_code == 401


def test_fake_token_is_401(client):
    r = client.get("/admin/orders", headers={"Authorization": "Bearer made.up.token"})
    assert r.status_code == 401


def test_edited_token_is_401(client, admin_headers):
    token = admin_headers["Authorization"].removeprefix("Bearer ")
    edited = token[:-3] + ("aaa" if not token.endswith("aaa") else "bbb")
    r = client.get("/admin/orders", headers={"Authorization": f"Bearer {edited}"})
    assert r.status_code == 401


def test_admin_sees_orders_with_customer_details(client, admin_headers, place_order):
    place_order([{"product_id": 1, "quantity": 1}])
    orders = client.get("/admin/orders", headers=admin_headers).json()
    assert len(orders) == 1
    assert orders[0]["customer_email"] == "thandi@example.com"
    detail = client.get(f"/admin/orders/{orders[0]['id']}", headers=admin_headers).json()
    assert detail["items"][0]["name"] == "Bucket Hat"


def test_filter_by_status(client, admin_headers, place_order):
    place_order([{"product_id": 1, "quantity": 1}])
    assert client.get("/admin/orders?status=paid", headers=admin_headers).json() == []
    assert client.get("/admin/orders?status=nonsense", headers=admin_headers).status_code == 422


def test_allowed_status_change(client, admin_headers, place_order):
    place_order([{"product_id": 1, "quantity": 1}])
    r = client.patch("/admin/orders/1/status", json={"status": "paid"}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "paid"


def test_disallowed_status_change_is_409(client, admin_headers, place_order):
    place_order([{"product_id": 1, "quantity": 1}])
    r = client.patch("/admin/orders/1/status", json={"status": "shipped"}, headers=admin_headers)
    assert r.status_code == 409


def test_cancelling_returns_stock(client, admin_headers, place_order):
    place_order([{"product_id": 1, "quantity": 3}])
    client.patch("/admin/orders/1/status", json={"status": "cancelled"}, headers=admin_headers)
    assert client.get("/products/1").json()["stock"] == 20
