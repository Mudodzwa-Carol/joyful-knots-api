-- Rebuilds every table from scratch. Safe for jk_dev and jk_test.
-- NEVER run this against a database with real orders: it deletes everything.
DROP TABLE IF EXISTS order_items, orders, products, admins CASCADE;

CREATE TABLE products (
  id           SERIAL PRIMARY KEY,
  name         TEXT NOT NULL,
  category     TEXT NOT NULL CHECK (category IN ('hat', 'scrunchie', 'bag')),
  price_cents  INTEGER NOT NULL CHECK (price_cents > 0),
  stock        INTEGER NOT NULL CHECK (stock >= 0),
  active       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
  id               SERIAL PRIMARY KEY,
  reference        TEXT NOT NULL UNIQUE,
  idempotency_key  TEXT NOT NULL UNIQUE,
  request_hash     TEXT NOT NULL,      -- fingerprint of the request that used the key
  customer_name    TEXT NOT NULL,
  customer_email   TEXT NOT NULL,
  customer_phone   TEXT,
  subtotal_cents   INTEGER NOT NULL CHECK (subtotal_cents >= 0),
  discount_cents   INTEGER NOT NULL CHECK (discount_cents >= 0),
  total_cents      INTEGER NOT NULL CHECK (total_cents >= 0),
  status           TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending', 'paid', 'shipped', 'delivered', 'cancelled')),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_items (
  order_id          INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id        INTEGER NOT NULL REFERENCES products(id),
  quantity          INTEGER NOT NULL CHECK (quantity > 0),
  unit_price_cents  INTEGER NOT NULL,   -- price at the moment of ordering
  discount_cents    INTEGER NOT NULL,
  line_total_cents  INTEGER NOT NULL,
  PRIMARY KEY (order_id, product_id)
);

CREATE TABLE admins (
  id             SERIAL PRIMARY KEY,
  email          TEXT NOT NULL UNIQUE,
  password_hash  TEXT NOT NULL
);

CREATE INDEX orders_status_idx ON orders (status);
