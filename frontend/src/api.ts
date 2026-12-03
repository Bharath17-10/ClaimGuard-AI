export type InsuranceType =
  | "health"
  | "bike"
  | "car"
  | "home"
  | "life"
  | "travel"
  | "shop"
  | "family"
  | "other";

export type User = {
  id: number;
  email: string;
  full_name: string;
  plan_tier: "free" | "plus" | "pro";
  phone_number: string | null;
  age_band: string | null;
  region: string | null;
  family_size: number | null;
  created_at: string;
};

export type ProfileUpdate = {
  full_name: string;
  phone_number: string;
  age_band: string | null;
  region: string | null;
  family_size: number | null;
};

export type Claim = {
  id: number;
  external_claim_id: string | null;
  insurance_type: InsuranceType;
  policy_id: number | null;
  policy_insurer_name: string | null;
  claimant_name: string | null;
  incident_date: string | null;
  claimed_amount: string | null;
  injury_or_damage_type: string | null;
  missing_info_flags: string[];
  contradiction_flags: string[];
  review_reasons: string[];
  status: "PENDING_REVIEW" | "COMPLETED";
  created_at: string;
};

export type ClaimSubmission = {
  insurance_type: InsuranceType;
  external_claim_id: string | null;
  policy_number: string | null;
  incident_date: string | null;
  claimed_amount: string | null;
  injury_or_damage_type: string | null;
};

export type PolicySubmission = {
  policy_number: string;
  insurance_type: InsuranceType;
  insurer_name: string;
  active: boolean;
  coverage_limit: string;
  valid_from: string;
  valid_until: string;
};

export type Policy = Omit<PolicySubmission, "insurer_name"> & {
  id: number;
  insurer_name: string | null;
};

export type ProviderStatus = {
  provider: ProviderName;
  model: string;
  api_key_env: string;
  key_configured: boolean;
  status:
    | "not_checked"
    | "not_configured"
    | "working"
    | "not_working"
    | "unavailable";
  message: string | null;
};

export type ProviderName = "groq" | "gemini" | "openrouter" | "huggingface";

export type TokenUsageSummary = {
  month: string;
  used_tokens: number;
  token_limit: number;
  remaining_tokens: number;
  resets_at: string;
};

export type RecommendationResponse = {
  status:
    | "success"
    | "not_configured"
    | "error"
    | "quota_exceeded"
    | "insufficient_tokens";
  provider: string | null;
  model: string | null;
  suggestions: string | null;
  message: string | null;
  disclaimer: string;
  token_usage: TokenUsageSummary | null;
  tokens_used_this_request: number | null;
  token_usage_is_estimated: boolean;
};

export type ClaimAssistanceDraft = {
  incident_date: string | null;
  claimed_amount: string | null;
  injury_or_damage_type: string | null;
};

export type ClaimVerification = {
  agreed: boolean;
  conflicting_fields: string[];
  notes: string;
};

export type ClaimAssistanceResponse = {
  status:
    | "verified_for_user_review"
    | "needs_human_review"
    | "not_configured"
    | "error"
    | "insufficient_tokens";
  workflow_id: string;
  insurance_type: InsuranceType;
  draft: ClaimAssistanceDraft | null;
  verification: ClaimVerification | null;
  provider: string | null;
  model: string | null;
  verification_provider: string | null;
  verification_model: string | null;
  attempts: number;
  redacted_identifiers: number;
  tokens_used_this_request: number;
  token_usage_is_estimated: boolean;
  estimated_cost_usd: string | null;
  token_usage: TokenUsageSummary | null;
  message: string;
  disclaimer: string;
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8001"
).replace(/\/$/, "");

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    ...options,
    credentials: "include",
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    const responseText = await response.text();
    try {
      if (responseText) {
        const body = JSON.parse(responseText);
        const detail = body.detail;
        message = typeof detail === "string" ? detail : JSON.stringify(detail ?? body);
      }
    } catch {
      if (responseText) message = responseText;
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function getCurrentUser(): Promise<User> {
  return request<User>("/auth/me");
}

export function registerAccount(
  email: string,
  fullName: string,
  password: string,
): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, full_name: fullName, password }),
  });
}

export function loginAccount(email: string, password: string): Promise<User> {
  return request<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function logoutAccount(): Promise<void> {
  return request<void>("/auth/logout", { method: "POST" });
}

export function updateProfile(profile: ProfileUpdate): Promise<User> {
  return request<User>("/auth/profile", {
    method: "PATCH",
    body: JSON.stringify(profile),
  });
}

export function listClaims(): Promise<Claim[]> {
  return request<Claim[]>("/claims?limit=100");
}

export function createClaim(claim: ClaimSubmission): Promise<Claim> {
  return request<Claim>("/claims", {
    method: "POST",
    body: JSON.stringify(claim),
  });
}

export function assistWithClaimIntake(
  sourceText: string,
  insuranceType: InsuranceType,
  aiConsent: boolean,
  provider: ProviderName,
  verificationProvider: ProviderName,
): Promise<ClaimAssistanceResponse> {
  return request<ClaimAssistanceResponse>("/claims/assist", {
    method: "POST",
    body: JSON.stringify({
      source_text: sourceText,
      insurance_type: insuranceType,
      ai_consent: aiConsent,
      provider,
      verification_provider: verificationProvider,
    }),
  });
}

export function listPolicies(): Promise<Policy[]> {
  return request<Policy[]>("/policies");
}

export function createPolicy(policy: PolicySubmission): Promise<Policy> {
  return request<Policy>("/policies", {
    method: "POST",
    body: JSON.stringify(policy),
  });
}

export function updatePolicyInsurer(
  policyNumber: string,
  insurerName: string,
): Promise<Policy> {
  return request<Policy>(`/policies/${encodeURIComponent(policyNumber)}/insurer`, {
    method: "PATCH",
    body: JSON.stringify({ insurer_name: insurerName }),
  });
}

export function getInsuranceRecommendations(
  insuranceTypes: InsuranceType[],
  aiConsent: boolean,
  provider: ProviderName,
): Promise<RecommendationResponse> {
  return request<RecommendationResponse>("/recommendations", {
    method: "POST",
    body: JSON.stringify({
      insurance_types: insuranceTypes,
      ai_consent: aiConsent,
      provider,
    }),
  });
}

export function getRecommendationUsage(): Promise<TokenUsageSummary> {
  return request<TokenUsageSummary>("/recommendations/usage");
}

export function getProviderStatus(): Promise<{ providers: ProviderStatus[] }> {
  return request<{ providers: ProviderStatus[] }>("/demo/provider-status");
}

export function checkProviderStatus(): Promise<{ providers: ProviderStatus[] }> {
  return request<{ providers: ProviderStatus[] }>("/demo/provider-status/check", {
    method: "POST",
  });
}

