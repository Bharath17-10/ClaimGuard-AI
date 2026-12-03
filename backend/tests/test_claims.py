import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.provider_comparison import _http_error_message


def register_user(client, email="person@example.com", full_name="A. Example"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "sample-password-123",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_test_policy(client, **overrides):
    payload = {
        "policy_number": "POL-1001",
        "insurance_type": "car",
        "insurer_name": "Tata AIG General Insurance",
        "active": True,
        "coverage_limit": "100000.00",
        "valid_from": "2025-01-01",
        "valid_until": "2027-12-31",
    }
    payload.update(overrides)
    return client.post("/api/v1/policies", json=payload)


def test_api_requires_user_login(client):
    response = client.get("/api/v1/claims")

    assert response.status_code == 401
    assert client.get("/api/v1/recommendations/usage").status_code == 401
    assert client.post(
        "/api/v1/billing/demo-upgrade",
        json={"plan_tier": "plus"},
    ).status_code == 401


def test_registration_creates_http_only_session_and_normalizes_email(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": " Person@Example.com ",
            "full_name": "A. Example",
            "password": "sample-password-123",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "person@example.com"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "claimguard_session" in cookie
    assert "password_hash" not in response.text
    assert client.get("/api/v1/auth/me").json()["full_name"] == "A. Example"


def test_registration_rejects_duplicate_email_and_short_password(client):
    register_user(client)

    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": "PERSON@example.com",
            "full_name": "Another Example",
            "password": "sample-password-123",
        },
    )
    weak_password = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "full_name": "New User",
            "password": "short",
        },
    )

    assert duplicate.status_code == 409
    assert weak_password.status_code == 422


def test_user_claims_are_private_and_scoped_to_account(client):
    register_user(client, "first@example.com", "First User")
    first_claim = client.post(
        "/api/v1/claims",
        json={
            "external_claim_id": "SAME-REFERENCE",
            "insurance_type": "bike",
            "claimed_amount": "1200.00",
            "injury_or_damage_type": "Bike damage",
        },
    )
    assert first_claim.status_code == 201
    assert first_claim.json()["claimant_name"] == "First User"

    second_client = TestClient(app)
    register_user(second_client, "second@example.com", "Second User")
    second_claim = second_client.post(
        "/api/v1/claims",
        json={
            "external_claim_id": "SAME-REFERENCE",
            "insurance_type": "home",
            "claimed_amount": "4500.00",
            "injury_or_damage_type": "Water damage",
        },
    )

    assert second_claim.status_code == 201
    assert second_claim.json()["claimant_name"] == "Second User"
    assert [claim["insurance_type"] for claim in client.get("/api/v1/claims").json()] == [
        "bike"
    ]
    assert [claim["insurance_type"] for claim in second_client.get("/api/v1/claims").json()] == [
        "home"
    ]
    assert (
        second_client.get(f"/api/v1/claims/{first_claim.json()['id']}").status_code
        == 404
    )
    second_client.close()


def test_users_can_have_policies_with_the_same_number(client):
    register_user(client, "first@example.com", "First User")
    policy = create_test_policy(client).json()
    updated = client.patch(
        f"/api/v1/policies/{policy['policy_number']}/insurer",
        json={"insurer_name": "Star Health & Allied Insurance"},
    )
    assert updated.status_code == 200
    assert updated.json()["insurer_name"] == "Star Health & Allied Insurance"

    second_client = TestClient(app)
    register_user(second_client, "second@example.com", "Second User")
    response = create_test_policy(second_client)
    updated_second_policy = second_client.patch(
        f"/api/v1/policies/{policy['policy_number']}/insurer",
        json={"insurer_name": "Unauthorized change"},
    )

    assert response.status_code == 201
    assert response.json()["insurance_type"] == "car"
    assert response.json()["insurer_name"] == "Tata AIG General Insurance"
    assert updated_second_policy.status_code == 200
    assert updated_second_policy.json()["insurer_name"] == "Unauthorized change"
    assert client.get(
        f"/api/v1/policies/{policy['policy_number']}"
    ).json()["insurer_name"] == "Star Health & Allied Insurance"
    assert len(second_client.get("/api/v1/policies").json()) == 1
    second_client.close()


def test_policy_requires_a_nonblank_insurer_name(client):
    register_user(client)

    response = create_test_policy(client, insurer_name="   ")

    assert response.status_code == 422


def test_claim_uses_only_policy_owned_by_signed_in_user(client):
    register_user(client, "first@example.com", "First User")
    assert create_test_policy(client).status_code == 201

    second_client = TestClient(app)
    register_user(second_client, "second@example.com", "Second User")
    response = second_client.post(
        "/api/v1/claims",
        json={
            "insurance_type": "car",
            "policy_number": "POL-1001",
            "claimed_amount": "2000.00",
            "injury_or_damage_type": "Vehicle damage",
        },
    )

    assert response.status_code == 201
    assert response.json()["policy_id"] is None
    assert "POLICY_NOT_FOUND" in response.json()["review_reasons"]
    second_client.close()


def test_incomplete_claim_is_saved_for_account_owner(client):
    register_user(client)
    response = client.post(
        "/api/v1/claims",
        json={"insurance_type": "health", "claimed_amount": "40000.00"},
    )

    assert response.status_code == 201
    claim = response.json()
    assert claim["claimant_name"] == "A. Example"
    assert claim["policy_id"] is None
    assert "MISSING_INFORMATION" in claim["review_reasons"]
    assert "INCIDENT_DATE" in claim["missing_info_flags"]


def test_policy_claim_validation_stays_within_account(client):
    register_user(client)
    assert create_test_policy(client, coverage_limit="1000.00").status_code == 201
    response = client.post(
        "/api/v1/claims",
        json={
            "insurance_type": "car",
            "policy_number": "POL-1001",
            "incident_date": "2026-03-10",
            "claimed_amount": "1500.00",
            "injury_or_damage_type": "Vehicle damage",
        },
    )

    assert response.status_code == 201
    claim = response.json()
    assert claim["status"] == "PENDING_REVIEW"
    assert claim["policy_insurer_name"] == "Tata AIG General Insurance"
    assert "CLAIM_EXCEEDS_COVERAGE_LIMIT" in claim["review_reasons"]


def test_logout_revokes_the_session(client):
    register_user(client)
    assert client.get("/api/v1/auth/me").status_code == 200

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_profile_can_store_contact_and_broad_recommendation_details(client):
    register_user(client)
    response = client.patch(
        "/api/v1/auth/profile",
        json={
            "full_name": "A. Example",
            "phone_number": "+91 9876543210",
            "age_band": "25_34",
            "region": "Karnataka",
            "family_size": 4,
        },
    )

    assert response.status_code == 200
    profile = response.json()
    assert profile["email"] == "person@example.com"
    assert profile["phone_number"] == "+91 9876543210"
    assert profile["age_band"] == "25_34"
    assert profile["region"] == "Karnataka"
    assert profile["family_size"] == 4
    assert "password_hash" not in response.text


def test_profile_requires_a_nonempty_phone_number(client):
    register_user(client)

    missing_phone = client.patch(
        "/api/v1/auth/profile",
        json={"full_name": "A. Example"},
    )
    blank_phone = client.patch(
        "/api/v1/auth/profile",
        json={"full_name": "A. Example", "phone_number": "   "},
    )

    assert missing_phone.status_code == 422
    assert blank_phone.status_code == 422


def test_recommendations_require_consent_and_do_not_send_identifiers(
    client, monkeypatch
):
    import app.services.recommendations as recommendations

    register_user(client, "private@example.com", "Private Name")
    client.patch(
        "/api/v1/auth/profile",
        json={
            "full_name": "Private Name",
            "phone_number": "+91 9999999999",
            "age_band": "35_44",
            "region": "Karnataka",
            "family_size": 3,
        },
    )
    assert create_test_policy(client, policy_number="PRIVATE-POLICY").status_code == 201
    monkeypatch.setattr(settings, "groq_api_key", "test-provider-secret")
    monkeypatch.setattr(settings, "groq_model", "test-model")

    sent_requests = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {"message": {"content": "Compare coverage and exclusions."}}
                ],
                "usage": {
                    "prompt_tokens": 50,
                    "completion_tokens": 30,
                    "total_tokens": 80,
                },
            }

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def post(self, url, *, headers, json, timeout):
            sent_requests.append({"url": url, "headers": headers, "body": json})
            return FakeResponse()

    monkeypatch.setattr(recommendations.httpx, "AsyncClient", FakeClient)
    rejected = client.post(
        "/api/v1/recommendations",
        json={"insurance_types": ["health"], "ai_consent": False},
    )
    assert rejected.status_code == 422

    response = client.post(
        "/api/v1/recommendations",
        json={
            "insurance_types": ["health", "family"],
            "ai_consent": True,
            "provider": "groq",
            "email": "should-not-be-forwarded@example.com",
            "phone_number": "should-not-be-forwarded",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "success"
    assert result["provider"] == "groq"
    assert result["suggestions"] == "Compare coverage and exclusions."
    assert result["tokens_used_this_request"] == 80
    assert result["token_usage"]["used_tokens"] == 80
    assert result["token_usage"]["remaining_tokens"] == 9_920
    assert client.get("/api/v1/recommendations/usage").json()["used_tokens"] == 80
    assert len(sent_requests) == 1
    prompt = str(sent_requests[0]["body"])
    assert "35_44" in prompt
    assert "Karnataka" in prompt
    assert "family" in prompt
    assert "Private Name" not in prompt
    assert "private@example.com" not in prompt
    assert "+91 9999999999" not in prompt
    assert "PRIVATE-POLICY" not in prompt
    assert "should-not-be-forwarded" not in prompt
    assert "test-provider-secret" not in response.text


def test_recommendations_call_the_selected_provider(client, monkeypatch):
    import app.services.recommendations as recommendations

    register_user(client)
    monkeypatch.setattr(settings, "groq_api_key", "groq-test-secret")
    monkeypatch.setattr(settings, "gemini_api_key", "gemini-test-secret")
    monkeypatch.setattr(settings, "gemini_model", "test-gemini-model")
    monkeypatch.setattr(settings, "openrouter_api_key", None)
    monkeypatch.setattr(settings, "huggingface_api_key", None)
    sent_requests = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "candidates": [
                    {"content": {"parts": [{"text": "Compare the exclusions."}]}}
                ],
                "usageMetadata": {"totalTokenCount": 20},
            }

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def post(self, url, *, headers, json, timeout):
            sent_requests.append({"url": url, "headers": headers})
            return FakeResponse()

    monkeypatch.setattr(recommendations.httpx, "AsyncClient", FakeClient)
    response = client.post(
        "/api/v1/recommendations",
        json={
            "insurance_types": ["health"],
            "ai_consent": True,
            "provider": "gemini",
        },
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "gemini"
    assert response.json()["suggestions"] == "Compare the exclusions."
    assert len(sent_requests) == 1
    assert "generativelanguage.googleapis.com" in sent_requests[0]["url"]
    assert sent_requests[0]["headers"]["x-goog-api-key"] == "gemini-test-secret"
    assert "gemini-test-secret" not in response.text


def test_unconfigured_selected_provider_does_not_fall_back(client, monkeypatch):
    register_user(client)
    monkeypatch.setattr(settings, "groq_api_key", "groq-test-secret")
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "openrouter_api_key", None)
    monkeypatch.setattr(settings, "huggingface_api_key", None)

    response = client.post(
        "/api/v1/recommendations",
        json={
            "insurance_types": ["health"],
            "ai_consent": True,
            "provider": "gemini",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "not_configured"
    assert response.json()["provider"] == "gemini"


def test_recommendations_explain_when_provider_is_not_configured(
    client, monkeypatch
):
    register_user(client)
    for key_name in (
        "groq_api_key",
        "gemini_api_key",
        "openrouter_api_key",
        "huggingface_api_key",
    ):
        monkeypatch.setattr(settings, key_name, None)

    response = client.post(
        "/api/v1/recommendations",
        json={"insurance_types": ["home"], "ai_consent": True},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "not_configured"
    assert "administrator" in response.json()["message"]


def test_ai_token_quota_is_tracked_and_blocks_requests_after_limit(client, monkeypatch):
    import app.services.recommendations as recommendations

    register_user(client)
    monkeypatch.setattr(settings, "groq_api_key", "test-provider-secret")
    monkeypatch.setattr(settings, "groq_model", "test-model")
    provider_calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [{"message": {"content": "Compare the policy terms."}}],
                "usage": {"total_tokens": 10_000},
            }

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def post(self, url, *, headers, json, timeout):
            provider_calls.append(url)
            return FakeResponse()

    monkeypatch.setattr(recommendations.httpx, "AsyncClient", FakeClient)
    payload = {"insurance_types": ["health"], "ai_consent": True}

    first = client.post("/api/v1/recommendations", json=payload)
    blocked = client.post("/api/v1/recommendations", json=payload)

    assert first.status_code == 200
    assert first.json()["token_usage"]["used_tokens"] == 10_000
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "quota_exceeded"
    assert "used all 10,000" in blocked.json()["message"]
    assert len(provider_calls) == 1


def test_billing_upgrade_requires_payment_and_does_not_change_token_limit(client):
    register_user(client)

    initial_usage = client.get("/api/v1/recommendations/usage")
    current_user = client.get("/api/v1/auth/me")
    upgrade = client.post(
        "/api/v1/billing/upgrade",
        json={"plan_tier": "plus"},
    )
    legacy_upgrade = client.post(
        "/api/v1/billing/demo-upgrade",
        json={"plan_tier": "pro"},
    )
    after_usage = client.get("/api/v1/recommendations/usage")
    after_user = client.get("/api/v1/auth/me")

    assert initial_usage.json()["token_limit"] == 10_000
    assert current_user.json()["plan_tier"] == "free"
    assert upgrade.status_code == 402
    assert "Payment is required" in upgrade.json()["detail"]
    assert legacy_upgrade.status_code == 402
    assert after_usage.json()["token_limit"] == 10_000
    assert after_user.json()["plan_tier"] == "free"


def test_frontend_origin_can_use_session_cookies(client):
    response = client.options(
        "/api/v1/auth/me",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_provider_status_requires_login_and_never_exposes_secrets(client, monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "test-secret-value")
    response = client.get("/api/v1/demo/provider-status")
    assert response.status_code == 401

    register_user(client)
    response = client.get("/api/v1/demo/provider-status")

    assert response.status_code == 200
    assert response.json()["providers"][0]["key_configured"] is True
    assert "test-secret-value" not in response.text


def test_provider_key_check_reports_authentication_without_exposing_keys(
    client, monkeypatch
):
    import app.services.provider_comparison as provider_comparison

    monkeypatch.setattr(settings, "groq_api_key", "test-secret-value")
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "openrouter_api_key", "invalid-test-secret")
    monkeypatch.setattr(settings, "huggingface_api_key", None)
    sent_headers = []

    class FakeResponse:
        def __init__(self, status_code):
            self.status_code = status_code
            self.is_success = status_code < 400

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def get(self, url, *, headers, timeout):
            sent_headers.append(headers)
            return FakeResponse(200 if "groq.com" in url else 401)

    monkeypatch.setattr(provider_comparison.httpx, "AsyncClient", FakeClient)
    register_user(client)

    response = client.post("/api/v1/demo/provider-status/check")
    statuses = {item["provider"]: item for item in response.json()["providers"]}

    assert response.status_code == 200
    assert statuses["groq"]["status"] == "working"
    assert statuses["gemini"]["status"] == "not_configured"
    assert statuses["openrouter"]["status"] == "not_working"
    assert statuses["huggingface"]["status"] == "not_configured"
    assert "test-secret-value" not in response.text
    assert "invalid-test-secret" not in response.text
    assert {"Authorization": "Bearer test-secret-value"} in sent_headers


@pytest.mark.parametrize(
    ("status_code", "expected_message"),
    [
        (402, "billing or credits"),
        (404, "model is unavailable"),
        (401, "API key is invalid"),
    ],
)
def test_provider_errors_explain_common_setup_issues(status_code, expected_message):
    assert expected_message in _http_error_message(status_code)
