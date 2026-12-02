import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.core import config
from app.db.base import Base
from app.main import app


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(config, "API_KEY", "test-api-key")
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def headers():
    return {"X-API-Key": "test-api-key"}


def create_test_policy(client, **overrides):
    payload = {
        "policy_number": "POL-1001",
        "active": True,
        "coverage_limit": "100000.00",
        "valid_from": "2025-01-01",
        "valid_until": "2027-12-31",
    }
    payload.update(overrides)
    return client.post("/api/v1/policies", json=payload, headers=headers())


def test_claim_over_limit_is_saved_for_human_review(client):
    assert create_test_policy(client).status_code == 201
    response = client.post(
        "/api/v1/claims",
        json={
            "external_claim_id": "EXT-001",
            "policy_number": "POL-1001",
            "claimant_name": "A. Example",
            "incident_date": "2026-03-10",
            "claimed_amount": "150000.00",
            "injury_or_damage_type": "Vehicle damage",
        },
        headers=headers(),
    )

    assert response.status_code == 201
    claim = response.json()
    assert claim["status"] == "PENDING_REVIEW"
    assert "CLAIM_EXCEEDS_COVERAGE_LIMIT" in claim["review_reasons"]


def test_duplicate_external_claim_id_is_rejected(client):
    assert create_test_policy(client).status_code == 201
    payload = {
        "external_claim_id": "EXT-DUP",
        "policy_number": "POL-1001",
        "claimant_name": "A. Example",
        "incident_date": "2026-03-10",
        "claimed_amount": "1000.00",
        "injury_or_damage_type": "Vehicle damage",
    }
    assert client.post("/api/v1/claims", json=payload, headers=headers()).status_code == 201
    duplicate = client.post("/api/v1/claims", json=payload, headers=headers())

    assert duplicate.status_code == 409


def test_api_requires_configured_key(client):
    response = client.get("/api/v1/claims")

    assert response.status_code == 401


def test_incomplete_claim_is_saved_with_clarification_flags(client):
    response = client.post(
        "/api/v1/claims",
        json={"claimed_amount": "40000.00"},
        headers=headers(),
    )

    assert response.status_code == 201
    claim = response.json()
    assert claim["policy_id"] is None
    assert "POLICY_NUMBER" in claim["missing_info_flags"]
    assert "CLAIMANT_NAME" in claim["missing_info_flags"]
    assert "MISSING_INFORMATION" in claim["review_reasons"]
