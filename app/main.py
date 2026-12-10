# app/main.py
from decimal import Decimal
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app.db import get_db
from app.fees import calculate_fee

app = FastAPI(title="Wiremit Transfers Service", version="1.0.0")

VALID_STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}
STATIC_DIR = Path(__file__).resolve().parent / "static"


class TransferCreate(BaseModel):
    customerId: int
    recipientId: int
    amount: Decimal


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return 400 with a clear message instead of FastAPI's default 422."""
    errors = "; ".join(
        f"{'.'.join(str(loc) for loc in err['loc'][1:])}: {err['msg']}"
        for err in exc.errors()
    )
    return JSONResponse(status_code=400, content={"detail": f"Invalid input: {errors}"})


def serialize_transfer(row: dict) -> dict:
    """Convert Decimal and datetime fields into JSON-friendly values."""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": float(row["amount"]),
        "fee": float(row["fee"]),
        "total": float(row["total"]),
        "status": row["status"],
        "createdAt": row["created_at"].isoformat() if hasattr(row["created_at"], "isoformat") else row["created_at"],
    }


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health_check(conn=Depends(get_db)):
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
        return {"status": "ok"}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "detail": f"Database unreachable: {exc}"},
        )


@app.post("/transfers", status_code=201)
def create_transfer(payload: TransferCreate, conn=Depends(get_db)):
    # 1. Validate amount and calculate fee
    try:
        fee = calculate_fee(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    amount = Decimal(str(payload.amount)).quantize(Decimal("0.01"))
    total = amount + fee

    with conn.cursor() as cur:
        # 2. Check customer exists
        cur.execute("SELECT id FROM customers WHERE id = %s;", (payload.customerId,))
        if not cur.fetchone():
            raise HTTPException(status_code=400, detail=f"Customer {payload.customerId} does not exist.")

        # 3. Check recipient exists and belongs to customer
        cur.execute(
            "SELECT id FROM recipients WHERE id = %s AND customer_id = %s;",
            (payload.recipientId, payload.customerId),
        )
        if not cur.fetchone():
            raise HTTPException(
                status_code=400,
                detail=f"Recipient {payload.recipientId} does not belong to customer {payload.customerId}.",
            )

        # 4. Insert transfer as PENDING
        cur.execute(
            """
            INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
            VALUES (%s, %s, %s, %s, %s, 'PENDING')
            RETURNING id, customer_id, recipient_id, amount, fee, total, status, created_at;
            """,
            (payload.customerId, payload.recipientId, amount, fee, total),
        )
        row = cur.fetchone()
        conn.commit()

    return serialize_transfer(row)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int, conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
            FROM transfers
            WHERE id = %s;
            """,
            (transfer_id,),
        )
        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail=f"Transfer {transfer_id} not found.")
    return serialize_transfer(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int, conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT id, status FROM transfers WHERE id = %s;", (transfer_id,))
        existing = cur.fetchone()

        if not existing:
            raise HTTPException(status_code=404, detail=f"Transfer {transfer_id} not found.")

        if existing["status"] != "PENDING":
            raise HTTPException(
                status_code=409,
                detail=f"Transfer {transfer_id} cannot be cancelled because its status is {existing['status']}.",
            )

        cur.execute(
            """
            UPDATE transfers
            SET status = 'CANCELLED'
            WHERE id = %s
            RETURNING id, customer_id, recipient_id, amount, fee, total, status, created_at;
            """,
            (transfer_id,),
        )
        updated = cur.fetchone()
        conn.commit()

    return serialize_transfer(updated)


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(
    customer_id: int,
    status: Optional[str] = Query(default=None),
    conn=Depends(get_db),
):
    if status is not None:
        status = status.upper()
        if status not in VALID_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status '{status}'. Must be one of: {', '.join(sorted(VALID_STATUSES))}.",
            )

    with conn.cursor() as cur:
        cur.execute("SELECT id FROM customers WHERE id = %s;", (customer_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found.")

        if status:
            cur.execute(
                """
                SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
                FROM transfers
                WHERE customer_id = %s AND status = %s
                ORDER BY created_at DESC;
                """,
                (customer_id, status),
            )
        else:
            cur.execute(
                """
                SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
                FROM transfers
                WHERE customer_id = %s
                ORDER BY created_at DESC;
                """,
                (customer_id,),
            )
        rows = cur.fetchall()

    return [serialize_transfer(row) for row in rows]


# --- Helper endpoints for the web frontend ---

@app.get("/customers")
def list_customers(conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT id, full_name, email FROM customers ORDER BY id ASC;")
        return cur.fetchall()


@app.get("/customers/{customer_id}/recipients")
def list_customer_recipients(customer_id: int, conn=Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, full_name, phone, country FROM recipients WHERE customer_id = %s ORDER BY id ASC;",
            (customer_id,),
        )
        return cur.fetchall()