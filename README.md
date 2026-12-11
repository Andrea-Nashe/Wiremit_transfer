# Wiremit Transfers Service

A first version of Wiremit's USD transfers service built with **PostgreSQL**, **Python (FastAPI)**, and a lightweight **green-and-black web UI**.

## Focus Area
I chose to focus primarily on **Data & SQL** (Task 1) alongside a clean FastAPI backend and simple frontend:
- **Database-level integrity:** Used `NUMERIC(10, 2)` for currency, `CHECK` constraints for transfer limits (`$10–$1,000`), minimum fees (`$2.00`), valid statuses, and a composite foreign key `(recipient_id, customer_id)` so a transfer can never reference another customer's recipient.
- **Query performance:** Added targeted composite indexes (`(customer_id, created_at DESC)` and `(status, created_at)`) to support both API pagination and the analytical queries in `db/queries.sql`.
- **Precision in code:** Replaced floating-point math with Python's `Decimal` module (`ROUND_HALF_UP`) in `app/fees.py`.

## How to Start the Service
Make sure [Docker Desktop](https://www.docker.com/products/docker-desktop/) is running, then run:

```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m pytest -v