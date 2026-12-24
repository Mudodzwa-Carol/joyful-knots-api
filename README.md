# Joyful Knots API

![tests](https://github.com/Mudodzwa-Carol/joyful-knots-api/actions/workflows/tests.yml/badge.svg)

A REST API that gives my crochet shop, **Joyful Knots**, a real backend: product listings, order placement and an admin area for managing orders. It's built with **Python, FastAPI and PostgreSQL**, with **36 automated tests** that run on every push through GitHub Actions.

## Why I built it

The Joyful Knots shop is a static website (HTML, CSS and JavaScript). It can show products and a cart, but it has nowhere to **save** an order and nothing that can be **trusted** to work out a price, because anything running in the browser can be edited by the customer. This API fills that gap, and it's the base for adding PayFast payments next.

## How it fits together

```
Shop (HTML/JS)  ──HTTP/JSON──▶  Joyful Knots API (FastAPI)  ──SQL──▶  PostgreSQL
```

The shop keeps the cart in the browser. At checkout it sends the whole cart to the API once. The API checks the request, looks up its own prices, saves the order and replies with an order reference.

## Endpoints

| Endpoint | Who can use it | What it does | Success | What can go wrong |
|---|---|---|---|---|
| `GET /health` | Anyone | Is the server running? | 200 | – |
| `GET /products` | Anyone | List products | 200 | – |
| `GET /products/{id}` | Anyone | One product | 200 | 404 |
| `POST /orders` | Anyone (needs an `Idempotency-Key` header) | Place an order | 201 (200 on a repeat) | 422 invalid data, 404 unknown product, 409 not enough stock or key reused for a different order |
| `GET /orders/{reference}` | Anyone with the reference | Check an order's status | 200 | 404, 429 too many lookups |
| `POST /auth/login` | Admin | Log in and get a token | 200 | 401, 429 too many attempts |
| `GET /admin/orders?status=` | Admin | List orders, optionally by status | 200 | 401, 422 |
| `GET /admin/orders/{id}` | Admin | One order with customer details | 200 | 401, 404 |
| `PATCH /admin/orders/{id}/status` | Admin | Change an order's status | 200 | 401, 404, 409 move not allowed, 422 |

Interactive docs are generated at `/docs` when the server is running.

### Example: placing an order

The shop sends only product IDs and quantities, plus a random `Idempotency-Key` that it creates when checkout opens:

```http
POST /orders
Content-Type: application/json
Idempotency-Key: 3f2b9c1e-7a44-4d0b-9a61-2c5e8d1f0b77

{
  "customer_name": "Thandi",
  "customer_email": "thandi@example.com",
  "items": [
    { "product_id": 1, "quantity": 2 },
    { "product_id": 4, "quantity": 10 }
  ]
}
```

The API prices the order from the database. The 10 scrunchies qualify for the bulk discount. It replies with `201 Created`:

```json
{
  "reference": "JK-4F9A1C07B2E3",
  "status": "pending",
  "subtotal_cents": 95000,
  "discount_cents": 4500,
  "total_cents": 90500,
  "created_at": "2026-12-15T12:42:11.524000+02:00",
  "items": [
    { "product_id": 1, "name": "Bucket Hat", "quantity": 2,
      "unit_price_cents": 25000, "discount_cents": 0, "line_total_cents": 50000 },
    { "product_id": 4, "name": "Chunky Scrunchie", "quantity": 10,
      "unit_price_cents": 4500, "discount_cents": 4500, "line_total_cents": 40500 }
  ]
}
```

If the same request is sent again with the same key, the API returns this same order with `200 OK` and creates nothing new. If the key is reused for a *different* order, the API refuses it with `409 Conflict`.

## Design decisions

- **Money is stored in whole cents.** R250.00 is stored as `25000`. Decimal numbers (floats) can't hold most prices exactly, and the small errors add up.
- **The server works out every price.** The shop only sends product IDs and quantities. Any price the browser sends is ignored, so a customer can't edit the cart to pay less.
- **Each order line stores the price at the time of ordering,** so changing a product's price later doesn't change past orders.
- **Orders are saved in one transaction.** The order, its lines and the stock update all succeed together or none of them happen, so a failure never leaves a half-saved order.
- **Row locking (`SELECT ... FOR UPDATE`)** stops two customers buying the last item at the same moment.
- **Idempotency keys.** The shop sends a random key with each checkout. If the same request arrives twice (a double tap or a network retry), the API returns the first order instead of creating a duplicate. A `UNIQUE` constraint covers the rare case of two copies arriving at exactly the same time, and reusing a key for a different order is rejected.
- **Bulk discount rule.** 10% off any line with 10 or more of the same product, with the discount rounded down to a whole cent. This logic lives in pure functions in `pricing.py`, so it's easy to unit test.
- **Order statuses follow allowed moves:** `pending → paid → shipped → delivered`, or `pending → cancelled`. Any other change is rejected with a 409, and cancelling an order puts its stock back.
- **Admin authentication.** Passwords are stored only as Argon2 hashes. A successful login returns a signed JWT that expires after 2 hours, so a token can't be forged or edited without the server's secret key. Login gives the same error for a wrong email and a wrong password, so it can't be used to find out which emails have accounts.
- **Customer privacy.** Orders get a long random reference instead of a guessable number. The public order lookup never returns the customer's email or phone number.
- **Rate limiting.** Login allows 5 attempts per 15 minutes per IP address, and order lookups allow 30 per minute, which slows down password guessing and reference guessing. Refused requests get `429 Too Many Requests` with a `Retry-After` header.
- **SQL injection protection.** Every user value is passed to the database as a parameter, never pasted into a SQL string.

## How idempotency and locking work

**Idempotency.** Each order row stores the `Idempotency-Key` it was created with (in a `UNIQUE` column), plus a **fingerprint** of the request: a SHA-256 hash of the customer details and the items, with repeated products merged and sorted so the order of lines doesn't matter. When a request arrives, the API looks the key up first:
- **Key not seen before:** create the order.
- **Key seen, same fingerprint:** it's a retry, so return the existing order with `200`.
- **Key seen, different fingerprint:** someone reused the key for a different order, so refuse it with `409`.

If two identical requests arrive at the same instant, both may pass the lookup, but the `UNIQUE` constraint lets only one insert succeed. The API catches the other's error, undoes its transaction, and then applies the same three rules. I tested this by sending 8 requests with one key at the same time: exactly one order was created.

**Rate limiting.** The limiter keeps, for each IP address, a queue of the times of its recent requests. On each request it drops times older than the window from the front of the queue. If the queue is still full, the request is refused with `429`, otherwise its time is added to the back. This is a "sliding window", so a client can't get a fresh allowance just by waiting for the clock to hit a new minute.

**Locking.** While building an order, the API reads each product with `SELECT ... FOR UPDATE`. That locks the product's row until the transaction ends, so a second order for the same product waits instead of reading stock that's about to change. Products are always locked **in order of product ID**. If two orders contain the same products, they queue up in the same sequence, so neither can end up waiting forever for a row the other holds (a deadlock). If anything fails part-way, the whole transaction is rolled back and the locks are released.

## Known limitations

These are deliberate trade-offs for this stage, and the next things I'd improve:

- **The rate limiter lives in memory.** Its counts reset when the server restarts, and each server process counts separately. With several servers, the counts would need to move to a shared store such as Redis. Behind a proxy or load balancer, the client's real IP address would also need to be read from the forwarding header.
- **Admin tokens can't be revoked** before they expire (2 hours). Logging out early would need a list of revoked tokens.
- **Not deployed yet,** so there's no live instance to try. Deploying to AWS is planned.

## Project structure

```
app/
  main.py          creates the app, CORS settings, /health
  db.py            one database connection (and transaction) per request
  models.py        what valid request data looks like (Pydantic)
  pricing.py       money maths as pure functions
  statuses.py      allowed order status changes
  auth.py          password hashing and JWT tokens
  orders_repo.py   shared SQL for reading orders
  rate_limit.py    sliding-window rate limiter
  routers/         products, orders and admin endpoints
tests/             36 pytest tests (unit and API)
schema.sql         creates the tables
seed.sql           sample products
create_admin.py    creates an admin login
Dockerfile         builds the API image
docker-compose.yml runs the API and PostgreSQL together
docker/initdb/     database setup scripts for the container
scripts/dev.sh     Docker shortcuts (Bash)
```

## Running it locally

You'll need Python 3.12+ and PostgreSQL.

1. Create two databases: `jk_dev` and `jk_test`.
2. Install the dependencies:
   ```
   python -m venv .venv
   .venv\Scripts\activate          # Windows (Mac/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your database password and a secret key:
   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
4. Create the tables and sample products:
   ```
   psql -U postgres -d jk_dev -f schema.sql
   psql -U postgres -d jk_dev -f seed.sql
   ```
5. Create an admin login: `python create_admin.py`
6. Start the API: `fastapi dev app/main.py`, then open http://127.0.0.1:8000/docs

## Running with Docker

The easiest way to run it: one command starts the API and a PostgreSQL database, with the tables and sample products already set up. You'll need Docker Desktop.

1. Copy `.env.example` to `.env` and set `SECRET_KEY` (the database settings in it are only used by the non-Docker setup):
   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Start everything:
   ```
   docker compose up --build
   ```
   Then open http://localhost:8000/docs
3. Create an admin login (in a second terminal):
   ```
   docker compose exec api python create_admin.py
   ```

From Git Bash, `scripts/dev.sh` wraps the common commands:

| Command | What it does |
|---|---|
| `./scripts/dev.sh up` | build and start in the background, wait until healthy |
| `./scripts/dev.sh test` | run the 36 tests inside the API container |
| `./scripts/dev.sh admin` | create an admin login |
| `./scripts/dev.sh logs` | follow the logs |
| `./scripts/dev.sh reset` | delete the database and start fresh with the sample products |
| `./scripts/dev.sh down` | stop everything (data is kept) |

How it's set up:
- **The API image** is built from the official slim Python image. Dependencies are installed in their own layer, so rebuilds after code changes are fast, and the app runs as an ordinary user, never root. `.env` and other local files are kept out of the image.
- **The database** runs PostgreSQL 16 with its data in a named volume, so it survives restarts. On the first start, scripts in `docker/initdb/` create the separate `jk_test` database, then `schema.sql` and `seed.sql` set up `jk_dev`.
- **Health checks:** the API only starts once the database accepts connections, and Docker checks the API's `/health` endpoint.
- **Port 5433:** the container database is published on port 5433, so it doesn't clash with a PostgreSQL already running on port 5432.

## Testing

```
pytest
```

The 36 tests cover:
- **Pricing:** totals, the exact point where the bulk discount starts, rounding, merging repeated products
- **Orders:** valid orders, invalid data, unknown products, not enough stock, faked prices, duplicate requests, a key reused for a different order, and rollback when part of an order fails
- **Rate limiting:** the limiter on its own (blocking, recovering after the window, counting clients separately), the 6th login attempt and the 31st lookup
- **Admin:** wrong passwords, missing, fake and edited tokens, status filters, allowed and disallowed status changes, stock returned on cancellation

Tests run against a separate `jk_test` database that's rebuilt before every test, so they can't affect each other or the development data. GitHub Actions runs the full suite on every push and pull request, using a fresh PostgreSQL service. A second job builds the Docker setup from scratch, checks the API responds, and runs the tests again inside the container.

## How I built it

I designed the API: which endpoints it needs, the order rules, the status flow and the security requirements. I used AI (Claude) to generate the implementation, then reviewed the code, ran it and tested it until I understood how each part works and why.

## What's next

- **PayFast sandbox payments:** receive PayFast's payment notification and verify that it genuinely came from PayFast before marking an order as paid
- **Simple fraud rules and an audit log**
- **Deployment to AWS**, using the Docker image, so the API has a live address
- **Connecting the Joyful Knots shop** to load products and place orders through the API
