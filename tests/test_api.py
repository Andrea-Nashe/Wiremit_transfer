# tests/test_api.py
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


class FakeCursor:
    def __init__(self, responses):
        self._responses = list(responses)
        self._current = None

    def execute(self, query, params=None):
        self._current = self._responses.pop(0) if self._responses else None

    def fetchone(self):
        return self._current

    def fetchall(self):
        return self._current if isinstance(self._current, list) else []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConnection:
    def __init__(self, responses):
        self._responses = responses
        self.committed = False

    def cursor(self):
        return FakeCursor(self._responses)

    def commit(self):
        self.committed = True

    def close(self):
        pass


def override_db(responses):
    def _dep():
        yield FakeConnection(responses)
    return _dep


client = TestClient(app)


def test_health_ok():
    app.dependency_overrides[get_db] = override_db([{"?column?": 1}])
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    app.dependency_overrides.clear()


def test_create_transfer_success():
    created_row = {
        "id": 10,
        "customer_id": 1,
        "recipient_id": 2,
        "amount": Decimal("100.00"),
        "fee": Decimal("3.00"),
        "total": Decimal("103.00"),
        "status": "PENDING",
        "created_at": datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc),
    }
    # Responses for: customer check, recipient check, INSERT RETURNING
    app.dependency_overrides[get_db] = override_db([{"id": 1}, {"id": 2}, created_row])

    res = client.post("/transfers", json={"customerId": 1, "recipientId": 2, "amount": 100})
    assert res.status_code == 201
    body = res.json()
    assert body["id"] == 10
    assert body["fee"] == 3.0
    assert body["total"] == 103.0
    assert body["status"] == "PENDING"
    app.dependency_overrides.clear()


def test_create_transfer_invalid_amount_returns_400():
    app.dependency_overrides[get_db] = override_db([])
    res = client.post("/transfers", json={"customerId": 1, "recipientId": 2, "amount": 5})
    assert res.status_code == 400
    assert "between 10.00 and 1000.00" in res.json()["detail"]
    app.dependency_overrides.clear()


def test_cancel_non_pending_transfer_returns_409():
    app.dependency_overrides[get_db] = override_db([{"id": 5, "status": "PAID"}])
    res = client.patch("/transfers/5/cancel")
    assert res.status_code == 409
    assert "PAID" in res.json()["detail"]
    app.dependency_overrides.clear()