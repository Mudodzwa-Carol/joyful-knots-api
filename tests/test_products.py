def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_lists_products(client):
    r = client.get("/products")
    assert r.status_code == 200
    assert len(r.json()) == 6


def test_one_product(client):
    r = client.get("/products/1")
    assert r.status_code == 200
    assert r.json()["name"] == "Bucket Hat"


def test_missing_product_is_404(client):
    assert client.get("/products/999").status_code == 404
