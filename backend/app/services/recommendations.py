import json
import math
from collections.abc import Callable
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.recommendation import RecommendationResponse, RecommendationRequest
from app.services.provider_comparison import (
    _chat_completion_text,
    _gemini_text,
    _http_error_message,
)

DISCLAIMER = (
    "General educational information only—not financial advice, a quote, a "
    "policy recommendation from an insurer, or confirmation of existing "
    "coverage. Verify details and exclusions with a licensed insurer or adviser."
)

SYSTEM_PROMPT = (
    "You provide general, educational insurance guidance for a person in India. "
    "Use only the anonymous profile categories in the request. Do not identify "
    "insurance companies or claim a product is the best or guaranteed. Do not "
    "claim to have searched insurer records or confirmed coverage. Explain "
    "which types of cover may be worth comparing and list practical features, "
    "exclusions, waiting periods, limits, and questions to verify with a "
    "licensed insurer or adviser. Keep the answer concise and cautious."
)

ResponseParser = Callable[[dict[str, Any]], str]


def get_provider_configs() -> list[dict[str, Any]]:
    return [
        {
            "provider": "groq",
            "model": settings.groq_model,
            "api_key": settings.groq_api_key,
            "url": "https://api.groq.com/openai/v1/chat/completions",
            "headers": {"Authorization": f"Bearer {settings.groq_api_key or ''}"},
            "parse": _chat_completion_text,
        },
        {
            "provider": "gemini",
            "model": settings.gemini_model,
            "api_key": settings.gemini_api_key,
            "url": (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent"
            ),
            "headers": {"x-goog-api-key": settings.gemini_api_key or ""},
            "parse": _gemini_text,
        },
        {
            "provider": "openrouter",
            "model": settings.openrouter_model,
            "api_key": settings.openrouter_api_key,
            "url": "https://openrouter.ai/api/v1/chat/completions",
            "headers": {
                "Authorization": f"Bearer {settings.openrouter_api_key or ''}"
            },
            "parse": _chat_completion_text,
        },
        {
            "provider": "huggingface",
            "model": settings.huggingface_model,
            "api_key": settings.huggingface_api_key,
            "url": "https://router.huggingface.co/v1/chat/completions",
            "headers": {
                "Authorization": f"Bearer {settings.huggingface_api_key or ''}"
            },
            "parse": _chat_completion_text,
        },
    ]


def _reported_token_count(provider: str, data: dict[str, Any]) -> int | None:
    usage = data.get("usageMetadata") if provider == "gemini" else data.get("usage")
    if not isinstance(usage, dict):
        return None

    total_key = "totalTokenCount" if provider == "gemini" else "total_tokens"
    total = usage.get(total_key)
    if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
        return total

    prompt_key, output_key = (
        ("promptTokenCount", "candidatesTokenCount")
        if provider == "gemini"
        else ("prompt_tokens", "completion_tokens")
    )
    prompt_tokens = usage.get(prompt_key)
    output_tokens = usage.get(output_key)
    if all(
        isinstance(count, int) and not isinstance(count, bool) and count >= 0
        for count in (prompt_tokens, output_tokens)
    ):
        return prompt_tokens + output_tokens
    return None


def _estimate_token_count(input_text: str, output_text: str) -> int:
    return max(1, math.ceil((len(input_text) + len(output_text)) / 3))


async def generate_insurance_suggestions(
    request: RecommendationRequest,
    *,
    age_band: str | None,
    region: str | None,
    family_size: int | None,
    existing_types: list[str],
) -> RecommendationResponse:
    providers = get_provider_configs()
    provider = (
        next(
            (config for config in providers if config["provider"] == request.provider),
            None,
        )
        if request.provider
        else next(
            (
                config
                for config in providers
                if config["api_key"] and config["api_key"].strip()
            ),
            None,
        )
    )
    if provider is not None and not (
        provider["api_key"] and provider["api_key"].strip()
    ):
        return RecommendationResponse(
            status="not_configured",
            provider=provider["provider"],
            model=provider["model"],
            message="The selected AI provider API key is not configured.",
            disclaimer=DISCLAIMER,
        )
    if provider is None:
        return RecommendationResponse(
            status="not_configured",
            message="AI suggestions are unavailable. Please contact the site administrator.",
            disclaimer=DISCLAIMER,
        )

    anonymous_profile = {
        "country": "India",
        "requested_insurance_types": [
            insurance_type.value for insurance_type in request.insurance_types
        ],
        "age_band": age_band,
        "state_or_region": region,
        "household_size": family_size,
        "insurance_types_already_listed_in_this_account": existing_types,
    }
    prompt = (
        "Provide general insurance comparison guidance for this anonymous "
        "profile. Existing coverage categories below are only the policies "
        "entered in this app; they are not a complete insurer-record search.\n"
        f"{json.dumps(anonymous_profile, ensure_ascii=True)}"
    )
    if provider["provider"] == "gemini":
        body = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": f"{SYSTEM_PROMPT}\n\n{prompt}",
                        }
                    ]
                }
            ],
            "generationConfig": {"maxOutputTokens": 600},
        }
    else:
        body = {
            "model": provider["model"],
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 600,
        }

    tokens_used: int | None = None
    usage_is_estimated = False
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                provider["url"],
                headers=provider["headers"],
                json=body,
                timeout=httpx.Timeout(30.0),
            )
        response.raise_for_status()
        provider_response = response.json()
        tokens_used = _reported_token_count(provider["provider"], provider_response)
        usage_is_estimated = tokens_used is None
        suggestions = provider["parse"](provider_response).strip()
        if tokens_used is None:
            tokens_used = _estimate_token_count(
                f"{SYSTEM_PROMPT}\n\n{prompt}",
                suggestions,
            )
        if not suggestions:
            return RecommendationResponse(
                status="error",
                provider=provider["provider"],
                model=provider["model"],
                message="The AI provider returned an empty response. Try again later.",
                disclaimer=DISCLAIMER,
                tokens_used_this_request=tokens_used,
                token_usage_is_estimated=usage_is_estimated,
            )
        return RecommendationResponse(
            status="success",
            provider=provider["provider"],
            model=provider["model"],
            suggestions=suggestions,
            disclaimer=DISCLAIMER,
            tokens_used_this_request=tokens_used,
            token_usage_is_estimated=usage_is_estimated,
        )
    except httpx.TimeoutException:
        message = "The AI provider request timed out. Try again later."
    except httpx.HTTPStatusError as exc:
        message = _http_error_message(exc.response.status_code)
    except httpx.HTTPError:
        message = "The AI provider could not be reached. Check the server connection."
    except (ValueError, KeyError, IndexError, TypeError):
        message = "The AI provider returned an unexpected response."

    return RecommendationResponse(
        status="error",
        provider=provider["provider"],
        model=provider["model"],
        message=message,
        disclaimer=DISCLAIMER,
        tokens_used_this_request=tokens_used,
        token_usage_is_estimated=usage_is_estimated,
    )
