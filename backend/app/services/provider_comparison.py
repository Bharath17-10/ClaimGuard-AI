import asyncio
from collections.abc import Callable
from typing import Any, Literal

import httpx
from pydantic import BaseModel

from app.core.config import settings

SYNTHETIC_SCENARIO = (
    "Synthetic training example S-1001 (fabricated; no real person or policy): "
    "an active policy has a $50,000 coverage limit; a vehicle-damage claim is "
    "$12,400; the incident occurred 30 days ago; all required documents are "
    "present; there are no contradictions. Provide a brief, cautious summary "
    "of what a human reviewer should verify. Do not approve, deny, or determine "
    "coverage. State that this is a synthetic example."
)

SYSTEM_INSTRUCTIONS = (
    "You are assisting a human insurance-claims reviewer using synthetic "
    "demonstration data only. Do not make decisions or give legal advice. "
    "Return a short review checklist and clearly state that a human must decide."
)


class ProviderResult(BaseModel):
    provider: str
    model: str
    api_key_env: str
    key_configured: bool
    status: Literal["success", "not_configured", "error"]
    result: str | None = None
    message: str | None = None


class ProviderKeyStatus(BaseModel):
    provider: str
    model: str
    api_key_env: str
    key_configured: bool
    status: Literal[
        "not_checked", "not_configured", "working", "not_working", "unavailable"
    ]
    message: str | None = None


class ProviderKeyStatusResponse(BaseModel):
    providers: list[ProviderKeyStatus]


class ProviderComparison(BaseModel):
    synthetic_only: Literal[True] = True
    scenario: str
    results: list[ProviderResult]


ResponseParser = Callable[[dict[str, Any]], str]


def get_provider_key_status() -> ProviderKeyStatusResponse:
    providers = (
        ("groq", settings.groq_model, "CLAIMGUARD_GROQ_API_KEY", settings.groq_api_key),
        (
            "gemini",
            settings.gemini_model,
            "CLAIMGUARD_GEMINI_API_KEY",
            settings.gemini_api_key,
        ),
        (
            "openrouter",
            settings.openrouter_model,
            "CLAIMGUARD_OPENROUTER_API_KEY",
            settings.openrouter_api_key,
        ),
        (
            "huggingface",
            settings.huggingface_model,
            "CLAIMGUARD_HUGGINGFACE_API_KEY",
            settings.huggingface_api_key,
        ),
    )
    return ProviderKeyStatusResponse(
        providers=[
            ProviderKeyStatus(
                provider=provider,
                model=model,
                api_key_env=api_key_env,
                key_configured=bool(api_key),
                status="not_checked" if api_key else "not_configured",
                message=(
                    "Select Check API keys to verify this provider."
                    if api_key
                    else f"Configure {api_key_env} on the backend."
                ),
            )
            for provider, model, api_key_env, api_key in providers
        ]
    )


async def check_provider_keys() -> ProviderKeyStatusResponse:
    providers = (
        (
            "groq",
            settings.groq_model,
            "CLAIMGUARD_GROQ_API_KEY",
            settings.groq_api_key,
            "https://api.groq.com/openai/v1/models",
        ),
        (
            "gemini",
            settings.gemini_model,
            "CLAIMGUARD_GEMINI_API_KEY",
            settings.gemini_api_key,
            "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
        ),
        (
            "openrouter",
            settings.openrouter_model,
            "CLAIMGUARD_OPENROUTER_API_KEY",
            settings.openrouter_api_key,
            "https://openrouter.ai/api/v1/auth/key",
        ),
        (
            "huggingface",
            settings.huggingface_model,
            "CLAIMGUARD_HUGGINGFACE_API_KEY",
            settings.huggingface_api_key,
            "https://huggingface.co/api/whoami-v2",
        ),
    )

    async def check_one(
        client: httpx.AsyncClient,
        provider: str,
        model: str,
        api_key_env: str,
        api_key: str | None,
        url: str,
    ) -> ProviderKeyStatus:
        if not api_key:
            return ProviderKeyStatus(
                provider=provider,
                model=model,
                api_key_env=api_key_env,
                key_configured=False,
                status="not_configured",
                message=f"Configure {api_key_env} on the backend.",
            )

        headers = (
            {"x-goog-api-key": api_key}
            if provider == "gemini"
            else {"Authorization": f"Bearer {api_key}"}
        )
        try:
            response = await client.get(
                url,
                headers=headers,
                timeout=httpx.Timeout(10.0),
            )
        except httpx.TimeoutException:
            status_value = "unavailable"
            message = "The provider check timed out."
        except httpx.HTTPError:
            status_value = "unavailable"
            message = "Could not reach the provider. Check the backend network connection."
        else:
            if response.is_success:
                status_value = "working"
                message = "Provider authentication succeeded."
            elif response.status_code in (401, 403):
                status_value = "not_working"
                message = "The API key is invalid or does not have permission."
            else:
                status_value = "unavailable"
                message = _http_error_message(response.status_code)

        return ProviderKeyStatus(
            provider=provider,
            model=model,
            api_key_env=api_key_env,
            key_configured=True,
            status=status_value,
            message=message,
        )

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *(
                check_one(client, provider, model, key_name, api_key, url)
                for provider, model, key_name, api_key, url in providers
            )
        )
    return ProviderKeyStatusResponse(providers=results)


def _chat_completion_text(payload: dict[str, Any]) -> str:
    content = payload["choices"][0]["message"]["content"]
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            item["text"] for item in content if isinstance(item, dict) and "text" in item
        )
    raise TypeError("Unexpected chat-completion response content")


def _gemini_text(payload: dict[str, Any]) -> str:
    parts = payload["candidates"][0]["content"]["parts"]
    return "\n".join(part["text"] for part in parts if "text" in part)


def _http_error_message(status_code: int) -> str:
    if status_code in (401, 403):
        return "The API key is invalid or does not have permission for this model."
    if status_code == 402:
        return "Provider billing or credits are required for this request."
    if status_code == 404:
        return "The model is unavailable or not enabled for this account."
    if status_code == 429:
        return "The provider rate limit was reached. Try again later."
    return f"The provider returned HTTP {status_code}."


async def _call_provider(
    client: httpx.AsyncClient,
    *,
    provider: str,
    model: str,
    api_key: str | None,
    api_key_env: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any],
    parse_response: ResponseParser,
) -> ProviderResult:
    if not api_key:
        return ProviderResult(
            provider=provider,
            model=model,
            api_key_env=api_key_env,
            key_configured=False,
            status="not_configured",
            message=f"Configure {api_key_env} on the backend.",
        )

    try:
        response = await client.post(
            url,
            headers=headers,
            json=body,
            timeout=httpx.Timeout(30.0),
        )
        response.raise_for_status()
        result = parse_response(response.json()).strip()
        if not result:
            return ProviderResult(
                provider=provider,
                model=model,
                api_key_env=api_key_env,
                key_configured=True,
                status="error",
                message="The provider returned an empty response.",
            )
        return ProviderResult(
            provider=provider,
            model=model,
            api_key_env=api_key_env,
            key_configured=True,
            status="success",
            result=result,
        )
    except httpx.TimeoutException:
        message = "The provider request timed out."
    except httpx.HTTPStatusError as exc:
        message = _http_error_message(exc.response.status_code)
    except httpx.HTTPError:
        message = "Could not reach the provider. Check the backend network connection."
    except (ValueError, KeyError, IndexError, TypeError):
        message = "The provider returned an unexpected response."

    return ProviderResult(
        provider=provider,
        model=model,
        api_key_env=api_key_env,
        key_configured=True,
        status="error",
        message=message,
    )


async def compare_synthetic_scenario() -> ProviderComparison:
    async with httpx.AsyncClient() as client:
        responses = await asyncio.gather(
            _call_provider(
                client,
                provider="groq",
                model=settings.groq_model,
                api_key=settings.groq_api_key,
                api_key_env="CLAIMGUARD_GROQ_API_KEY",
                url="https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.groq_api_key or ''}"},
                body={
                    "model": settings.groq_model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": SYNTHETIC_SCENARIO},
                    ],
                    "max_tokens": 250,
                },
                parse_response=_chat_completion_text,
            ),
            _call_provider(
                client,
                provider="gemini",
                model=settings.gemini_model,
                api_key=settings.gemini_api_key,
                api_key_env="CLAIMGUARD_GEMINI_API_KEY",
                url=(
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.gemini_model}:generateContent"
                ),
                headers={"x-goog-api-key": settings.gemini_api_key or ""},
                body={
                    "contents": [
                        {
                            "parts": [
                                {
                                    "text": (
                                        f"{SYSTEM_INSTRUCTIONS}\n\n"
                                        f"{SYNTHETIC_SCENARIO}"
                                    )
                                }
                            ]
                        }
                    ],
                    "generationConfig": {"maxOutputTokens": 250},
                },
                parse_response=_gemini_text,
            ),
            _call_provider(
                client,
                provider="openrouter",
                model=settings.openrouter_model,
                api_key=settings.openrouter_api_key,
                api_key_env="CLAIMGUARD_OPENROUTER_API_KEY",
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openrouter_api_key or ''}"
                },
                body={
                    "model": settings.openrouter_model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": SYNTHETIC_SCENARIO},
                    ],
                    "max_tokens": 250,
                },
                parse_response=_chat_completion_text,
            ),
            _call_provider(
                client,
                provider="huggingface",
                model=settings.huggingface_model,
                api_key=settings.huggingface_api_key,
                api_key_env="CLAIMGUARD_HUGGINGFACE_API_KEY",
                url="https://router.huggingface.co/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.huggingface_api_key or ''}"
                },
                body={
                    "model": settings.huggingface_model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": SYNTHETIC_SCENARIO},
                    ],
                    "max_tokens": 250,
                },
                parse_response=_chat_completion_text,
            ),
        )

    return ProviderComparison(
        scenario="Synthetic claim S-1001",
        results=responses,
    )
