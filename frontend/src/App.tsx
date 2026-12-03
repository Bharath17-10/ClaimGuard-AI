import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import {
  ApiError,
  assistWithClaimIntake,
  checkProviderStatus,
  createClaim,
  createPolicy,
  getProviderStatus,
  getInsuranceRecommendations,
  getRecommendationUsage,
  getCurrentUser,
  listClaims,
  listPolicies,
  loginAccount,
  logoutAccount,
  registerAccount,
  updateProfile,
  updatePolicyInsurer,
} from "./api";
import { insurerDirectory } from "./insurers";
import type {
  Claim,
  ClaimAssistanceResponse,
  ClaimSubmission,
  InsuranceType,
  Policy,
  PolicySubmission,
  ProfileUpdate,
  ProviderName,
  ProviderStatus,
  RecommendationResponse,
  TokenUsageSummary,
  User,
} from "./api";

type AuthMode = "login" | "register";
type EntryTab = "claim" | "policy";
type InsuranceFilter = InsuranceType | "all";
type RecommendationTable = {
  intro: string[];
  headers: string[];
  rows: string[][];
  trailing: string[];
};

const INSURANCE_TYPES: {
  value: InsuranceType;
  label: string;
  icon: string;
  description: string;
}[] = [
  { value: "health", label: "Health", icon: "+", description: "Medical and hospital claims" },
  { value: "bike", label: "Bike", icon: "⌁", description: "Two-wheeler insurance claims" },
  { value: "car", label: "Car", icon: "▰", description: "Car insurance claims" },
  { value: "home", label: "Home", icon: "⌂", description: "Home and property claims" },
  { value: "life", label: "Life", icon: "♡", description: "Life insurance claims" },
  { value: "travel", label: "Travel", icon: "✈", description: "Travel insurance claims" },
  { value: "shop", label: "Shop", icon: "▦", description: "Shop and business insurance" },
  { value: "family", label: "Family", icon: "♡", description: "Family health protection" },
  { value: "other", label: "Other", icon: "◇", description: "Other insurance claims" },
];

const AGE_BANDS = [
  ["under_18", "Under 18"],
  ["18_24", "18–24"],
  ["25_34", "25–34"],
  ["35_44", "35–44"],
  ["45_54", "45–54"],
  ["55_64", "55–64"],
  ["65_plus", "65+"],
] as const;

function formatAmount(amount: string | null) {
  if (amount === null) return "Amount not provided";
  return new Intl.NumberFormat(undefined, {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(Number(amount));
}

function formatDate(value: string | null) {
  if (!value) return "Date not provided";
  return new Date(`${value}T00:00:00`).toLocaleDateString();
}

function formatReason(reason: string) {
  return reason.toLowerCase().replaceAll("_", " ");
}

function insuranceLabel(value: InsuranceType) {
  return INSURANCE_TYPES.find((type) => type.value === value)?.label ?? "Other";
}

function policyInsurerName(policy: Policy) {
  return policy.insurer_name?.replace(/^Sample: /, "") ?? "";
}

function policyPortalUrl(policy: Policy) {
  const insurerName = policyInsurerName(policy);
  return insurerDirectory[policy.insurance_type]?.find(
    (insurer) => insurer.name === insurerName,
  )?.portalUrl;
}

function providerLabel(provider: string) {
  const labels: Record<string, string> = {
    groq: "Groq",
    gemini: "Gemini",
    openrouter: "OpenRouter",
    huggingface: "Hugging Face",
  };
  return labels[provider.toLowerCase()] ?? provider;
}

function providerStatusLabel(status: ProviderStatus["status"]) {
  const labels: Record<ProviderStatus["status"], string> = {
    not_checked: "Not checked",
    not_configured: "Not configured",
    working: "Key working",
    not_working: "Key not working",
    unavailable: "Could not verify",
  };
  return labels[status];
}

function claimStatusLabel(status: Claim["status"]) {
  return status === "COMPLETED" ? "Done" : "Under review";
}

function isMarkdownTableRow(line: string) {
  const trimmed = line.trim();
  return trimmed.startsWith("|") && trimmed.endsWith("|");
}

function isMarkdownTableDivider(line: string) {
  return /^\|\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$/.test(line.trim());
}

function splitMarkdownTableRow(line: string) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function parseRecommendationTable(text: string): RecommendationTable | null {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  const headerIndex = lines.findIndex(
    (line, index) =>
      isMarkdownTableRow(line) &&
      index + 1 < lines.length &&
      isMarkdownTableDivider(lines[index + 1]),
  );
  if (headerIndex < 0) return null;

  const headers = splitMarkdownTableRow(lines[headerIndex]);
  const rows: string[][] = [];
  let index = headerIndex + 2;
  while (index < lines.length) {
    if (!lines[index].trim()) {
      index += 1;
      continue;
    }
    if (!isMarkdownTableRow(lines[index])) break;
    rows.push(splitMarkdownTableRow(lines[index]));
    index += 1;
  }

  return {
    intro: lines.slice(0, headerIndex).map((line) => line.trim()).filter(Boolean),
    headers,
    rows,
    trailing: lines.slice(index).map((line) => line.trim()).filter(Boolean),
  };
}

function renderRecommendationInline(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) => {
    const boldText = part.match(/^\*\*(.+)\*\*$/);
    return boldText
      ? <strong key={index}>{boldText[1]}</strong>
      : part.replace(/\*/g, "");
  });
}

function RecommendationPoints({ text }: { text: string }) {
  const points = text
    .replace(/<br\s*\/?>/gi, "\n")
    .split(/\n|•/)
    .map((point) => point.replace(/^\s*[-*]\s*/, "").trim())
    .filter(Boolean);

  if (points.length > 1) {
    return (
      <ul className="recommendation-points">
        {points.map((point, index) => (
          <li key={index}>{renderRecommendationInline(point)}</li>
        ))}
      </ul>
    );
  }

  return (
    <p className="recommendation-point">
      {renderRecommendationInline(points[0] ?? text)}
    </p>
  );
}

function RecommendationContent({ text }: { text: string }) {
  const table = parseRecommendationTable(text);
  if (!table) {
    return (
      <div className="recommendation-content">
        {text
          .replace(/<br\s*\/?>/gi, "\n")
          .split(/\n{2,}/)
          .map((paragraph, index) => (
            <p className="recommendation-paragraph" key={index}>
              {renderRecommendationInline(paragraph.trim().replace(/^#{1,6}\s*/, ""))}
            </p>
          ))}
      </div>
    );
  }

  return (
    <div className="recommendation-content">
      {table.intro.map((line, index) => (
        <p className={index === 0 ? "recommendation-lead" : "recommendation-paragraph"} key={index}>
          {renderRecommendationInline(line.replace(/^#{1,6}\s*/, ""))}
        </p>
      ))}
      <div className="recommendation-cards">
        {table.rows.map((row, rowIndex) => (
          <article className="recommendation-card" key={`${row[0] ?? "option"}-${rowIndex}`}>
            <header className="recommendation-card-heading">
              <span aria-hidden="true">{String(rowIndex + 1).padStart(2, "0")}</span>
              <h4>{renderRecommendationInline(row[0] ?? "Insurance option")}</h4>
            </header>
            <div className="recommendation-card-details">
              {table.headers.slice(1).map((header, cellIndex) => {
                const detail = row[cellIndex + 1]?.replace(/<br\s*\/?>/gi, "\n").trim();
                if (!detail) return null;
                return (
                  <section className="recommendation-card-detail" key={header}>
                    <h5>{header}</h5>
                    <RecommendationPoints text={detail} />
                  </section>
                );
              })}
            </div>
          </article>
        ))}
      </div>
      {table.trailing.map((line, index) => (
        <p className="recommendation-paragraph" key={index}>
          {renderRecommendationInline(line.replace(/^#{1,6}\s*/, ""))}
        </p>
      ))}
    </div>
  );
}

function InsurerDirectory({ insuranceTypes }: { insuranceTypes: InsuranceType[] }) {
  const categories = INSURANCE_TYPES
    .filter((type) => insuranceTypes.includes(type.value))
    .map((type) => ({
      ...type,
      insurers: insurerDirectory[type.value] ?? [],
    }));
  const listedCategories = categories.filter((category) => category.insurers.length);
  const unlistedCategories = categories.filter((category) => !category.insurers.length);

  return (
    <section className="insurer-directory" aria-label="Companies to explore">
      <div className="insurer-directory-heading">
        <p className="eyebrow">OFFICIAL INSURER LINKS</p>
        <h4>Companies to explore</h4>
        <p>
          Browse plans and contact these insurers directly. This is an
          informational list, not a ranking or endorsement.
        </p>
      </div>
      <div className="insurer-category-list">
        {listedCategories.map((category, index) => (
          <details
            className="insurer-category"
            key={category.value}
            open={index === 0}
          >
            <summary>
              <span>{category.label}</span>
              <span>{category.insurers.length} companies</span>
            </summary>
            <div className="insurer-card-list">
              {category.insurers.map((insurer) => (
                <article className="insurer-card" key={insurer.name}>
                  <h5>{insurer.name}</h5>
                  <p>
                    Check current plans, eligibility, exclusions, and prices
                    with the insurer.
                  </p>
                  <div className="insurer-card-links">
                    <a
                      href={insurer.plansUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Explore plans
                    </a>
                    <a
                      href={insurer.contactUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Contact / support
                    </a>
                  </div>
                </article>
              ))}
            </div>
          </details>
        ))}
      </div>
      {unlistedCategories.length > 0 && (
        <p className="insurer-directory-note">
          We don’t have a curated list for{" "}
          {unlistedCategories.map((category) => category.label).join(", ")} yet.
          Choose a more specific insurance type to see companies.
        </p>
      )}
      <p className="insurer-directory-note">
        Links open official insurer websites. Compare terms and confirm details
        directly before buying; ClaimGuard doesn’t sell policies.
      </p>
    </section>
  );
}

const BILLING_PLANS = [
  { tier: "free" as const, name: "Free", monthlyTokens: 10_000 },
  { tier: "plus" as const, name: "Plus", monthlyTokens: 25_000 },
  { tier: "pro" as const, name: "Pro", monthlyTokens: 50_000 },
];

function BillingPage({
  currentPlan,
  onBack,
}: {
  currentPlan: User["plan_tier"];
  onBack: () => void;
}) {
  const planRank = { free: 0, plus: 1, pro: 2 };
  const [paymentMessage, setPaymentMessage] = useState("");

  return (
    <main className="app-shell billing-page">
      <header className="portal-header">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">CG</span>
          <div>
            <p className="eyebrow">CLAIMGUARD ACCOUNT</p>
            <h1>Demo payment</h1>
          </div>
        </div>
        <button className="button-secondary" type="button" onClick={onBack}>
          Back to dashboard
        </button>
      </header>
      <section className="billing-intro">
        <p className="eyebrow">DEMO CHECKOUT</p>
        <h2>Get more AI tokens</h2>
        <p>
          Choose a plan to preview the payment step. This demo does not process
          payment or change your plan or token allowance.
        </p>
      </section>
      {paymentMessage && (
        <div className="alert alert-error billing-payment-message" role="alert">
          {paymentMessage}
        </div>
      )}
      <div className="billing-plan-grid">
        {BILLING_PLANS.map((plan) => {
          const isCurrent = currentPlan === plan.tier;
          const canUpgrade = planRank[plan.tier] > planRank[currentPlan];
          return (
            <article
              className={`billing-plan-card ${isCurrent ? "current" : ""}`}
              key={plan.tier}
            >
              <p className="eyebrow">
                {isCurrent
                  ? "YOUR CURRENT PLAN"
                  : plan.tier === "free"
                    ? "FREE PLAN"
                    : "DEMO PLAN"}
              </p>
              <h3>{plan.name}</h3>
              <strong className="billing-token-count">
                {plan.monthlyTokens.toLocaleString()}
              </strong>
              <p className="billing-token-caption">AI tokens each month</p>
              <button
                type="button"
                className={canUpgrade ? "button-primary" : "button-secondary"}
                disabled={!canUpgrade}
                onClick={() => {
                  if (canUpgrade) {
                    setPaymentMessage(
                      `Payment would be required for ${plan.name}. This demo does not process payment or change your plan or tokens.`,
                    );
                  }
                }}
              >
                {isCurrent
                  ? "Current plan"
                  : canUpgrade
                    ? "Preview demo payment"
                    : "Included"}
              </button>
            </article>
          );
        })}
      </div>
      <p className="billing-payment-note">
        Demo only: no payment is processed and no extra tokens are granted.
        Never enter real card details on this page.
      </p>
    </main>
  );
}

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authMode, setAuthMode] = useState<AuthMode>("login");
  const [entryTab, setEntryTab] = useState<EntryTab>("claim");
  const [insuranceFilter, setInsuranceFilter] = useState<InsuranceFilter>("all");
  const [claims, setClaims] = useState<Claim[]>([]);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [providerStatuses, setProviderStatuses] = useState<ProviderStatus[]>([]);
  const [selectedProvider, setSelectedProvider] = useState<ProviderName | "">("");
  const [claimPrimaryProvider, setClaimPrimaryProvider] =
    useState<ProviderName | "">("");
  const [claimVerifierProvider, setClaimVerifierProvider] =
    useState<ProviderName | "">("");
  const [claimSourceText, setClaimSourceText] = useState("");
  const [claimAiConsent, setClaimAiConsent] = useState(false);
  const [claimAssistanceResult, setClaimAssistanceResult] =
    useState<ClaimAssistanceResponse | null>(null);
  const [claimAssistantError, setClaimAssistantError] = useState("");
  const [claimFormValues, setClaimFormValues] = useState({
    insurance_type: "health" as InsuranceType,
    incident_date: "",
    claimed_amount: "",
    injury_or_damage_type: "",
  });
  const [tokenUsage, setTokenUsage] = useState<TokenUsageSummary | null>(null);
  const [recommendation, setRecommendation] =
    useState<RecommendationResponse | null>(null);
  const [showInsurerDirectory, setShowInsurerDirectory] = useState(false);
  const [showBilling, setShowBilling] = useState(false);
  const [recommendationTypes, setRecommendationTypes] = useState<InsuranceType[]>([
    "health",
    "bike",
    "car",
    "home",
    "shop",
    "family",
  ]);
  const [recommendationConsent, setRecommendationConsent] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [recommending, setRecommending] = useState(false);
  const [assistingClaim, setAssistingClaim] = useState(false);
  const [checkingProviderStatuses, setCheckingProviderStatuses] = useState(false);
  const [policyInsuranceType, setPolicyInsuranceType] =
    useState<InsuranceType>("health");
  const [policyInsurerSelection, setPolicyInsurerSelection] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    async function restoreSession() {
      try {
        const signedInUser = await getCurrentUser();
        const [claimResult, policyResult, usageResult, providerStatusResult] =
          await Promise.all([
            listClaims(),
            listPolicies(),
            getRecommendationUsage(),
            getProviderStatus(),
          ]);
        if (active) {
          setUser(signedInUser);
          setClaims(claimResult);
          setPolicies(policyResult);
          setTokenUsage(usageResult);
          setProviderStatuses(providerStatusResult.providers);
        }
      } catch (requestError) {
        if (
          active &&
          !(requestError instanceof ApiError && requestError.status === 401)
        ) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not connect to ClaimGuard.",
          );
        }
      } finally {
        if (active) setAuthReady(true);
      }
    }
    void restoreSession();
    return () => {
      active = false;
    };
  }, []);

  const visibleClaims = useMemo(
    () =>
      insuranceFilter === "all"
        ? claims
        : claims.filter((claim) => claim.insurance_type === insuranceFilter),
    [claims, insuranceFilter],
  );
  const pendingCount = claims.filter(
    (claim) => claim.status === "PENDING_REVIEW",
  ).length;
  const flaggedCount = claims.filter(
    (claim) => claim.review_reasons.length > 0,
  ).length;
  const selectedProviderStatus = providerStatuses.find(
    (provider) => provider.provider === selectedProvider,
  );
  const selectedProviderCanRun =
    !!selectedProviderStatus?.key_configured &&
    selectedProviderStatus.status !== "not_working";
  const claimPrimaryStatus = providerStatuses.find(
    (provider) => provider.provider === claimPrimaryProvider,
  );
  const claimVerifierStatus = providerStatuses.find(
    (provider) => provider.provider === claimVerifierProvider,
  );
  const claimProvidersCanRun =
    !!claimPrimaryStatus?.key_configured &&
    claimPrimaryStatus.status !== "not_working" &&
    !!claimVerifierStatus?.key_configured &&
    claimVerifierStatus.status !== "not_working" &&
    claimPrimaryProvider !== claimVerifierProvider;

  async function refreshDashboard() {
    setLoading(true);
    setError("");
    try {
      const [claimResult, policyResult, usageResult, providerStatusResult] =
        await Promise.all([
        listClaims(),
        listPolicies(),
        getRecommendationUsage(),
        getProviderStatus(),
      ]);
      setClaims(claimResult);
      setPolicies(policyResult);
      setTokenUsage(usageResult);
      setProviderStatuses(providerStatusResult.providers);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not refresh your dashboard.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const password = String(form.get("password") ?? "");
    const fullName = String(form.get("full_name") ?? "").trim();
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const signedInUser =
        authMode === "register"
          ? await registerAccount(email, fullName, password)
          : await loginAccount(email, password);
      setUser(signedInUser);
      const [claimResult, policyResult, usageResult, providerStatusResult] =
        await Promise.all([
        listClaims(),
        listPolicies(),
        getRecommendationUsage(),
        getProviderStatus(),
      ]);
      setClaims(claimResult);
      setPolicies(policyResult);
      setTokenUsage(usageResult);
      setProviderStatuses(providerStatusResult.providers);
      setNotice(`Welcome${signedInUser.full_name ? `, ${signedInUser.full_name}` : ""}.`);
    } catch (requestError) {
      setUser(null);
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not sign in.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function signOut() {
    setSigningOut(true);
    setError("");
    try {
      await logoutAccount();
      setUser(null);
      setClaims([]);
      setPolicies([]);
      setProviderStatuses([]);
      setSelectedProvider("");
      setClaimPrimaryProvider("");
      setClaimVerifierProvider("");
      setClaimSourceText("");
      setClaimAiConsent(false);
      setClaimAssistanceResult(null);
      setTokenUsage(null);
      setShowBilling(false);
      setNotice("");
      setInsuranceFilter("all");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not sign out.",
      );
    } finally {
      setSigningOut(false);
    }
  }

  async function submitClaim(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const claim: ClaimSubmission = {
      insurance_type: String(form.get("insurance_type")) as InsuranceType,
      external_claim_id:
        String(form.get("external_claim_id") ?? "").trim() || null,
      policy_number: String(form.get("policy_number") ?? "").trim() || null,
      incident_date: String(form.get("incident_date") ?? "") || null,
      claimed_amount: String(form.get("claimed_amount") ?? "") || null,
      injury_or_damage_type:
        String(form.get("injury_or_damage_type") ?? "").trim() || null,
    };
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const created = await createClaim(claim);
      setClaims((current) => [created, ...current]);
      formElement.reset();
      setClaimFormValues({
        insurance_type: "health",
        incident_date: "",
        claimed_amount: "",
        injury_or_damage_type: "",
      });
      setClaimSourceText("");
      setClaimAiConsent(false);
      setClaimAssistanceResult(null);
      setNotice("Your claim was saved and is awaiting review.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not submit your claim.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function requestClaimAssistance() {
    if (!claimPrimaryProvider || !claimVerifierProvider) return;
    setAssistingClaim(true);
    setClaimAssistantError("");
    setError("");
    setNotice("");
    setClaimAssistanceResult(null);
    try {
      const result = await assistWithClaimIntake(
        claimSourceText,
        claimFormValues.insurance_type,
        claimAiConsent,
        claimPrimaryProvider,
        claimVerifierProvider,
      );
      setClaimAssistanceResult(result);
      if (result.token_usage) setTokenUsage(result.token_usage);
    } catch (requestError) {
      const message = requestError instanceof Error
        ? requestError.message
        : "Could not prepare an AI-assisted claim draft.";
      setClaimAssistantError(message);
      setError("");
    } finally {
      setAssistingClaim(false);
    }
  }

  function applyClaimDraft() {
    const draft = claimAssistanceResult?.draft;
    if (
      claimAssistanceResult?.status !== "verified_for_user_review" ||
      !draft
    ) {
      return;
    }
    setClaimFormValues({
      insurance_type: claimAssistanceResult.insurance_type,
      incident_date: draft.incident_date ?? "",
      claimed_amount: draft.claimed_amount ?? "",
      injury_or_damage_type: draft.injury_or_damage_type ?? "",
    });
    setNotice(
      "Verified draft copied to the form. Review every field, add any identifiers manually, and save it yourself.",
    );
    setClaimAssistanceResult(null);
  }

  async function checkProviderKeys() {
    setCheckingProviderStatuses(true);
    setError("");
    try {
      const result = await checkProviderStatus();
      setProviderStatuses(result.providers);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not check provider API keys.",
      );
    } finally {
      setCheckingProviderStatuses(false);
    }
  }

  async function submitPolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const insurerName =
      policyInsurerSelection === "__other__"
        ? String(form.get("custom_insurer_name") ?? "").trim()
        : policyInsurerSelection;
    const policy: PolicySubmission = {
      policy_number: String(form.get("policy_number") ?? "").trim(),
      insurance_type: String(form.get("insurance_type")) as InsuranceType,
      insurer_name: insurerName,
      active: form.get("active") === "on",
      coverage_limit: String(form.get("coverage_limit") ?? ""),
      valid_from: String(form.get("valid_from") ?? ""),
      valid_until: String(form.get("valid_until") ?? ""),
    };
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const created = await createPolicy(policy);
      setPolicies((current) => [created, ...current]);
      formElement.reset();
      setPolicyInsuranceType("health");
      setPolicyInsurerSelection("");
      setNotice(`${created.insurer_name} policy added to your account.`);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not add your policy.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function savePolicyInsurer(
    policy: Policy,
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const insurerName = String(form.get("insurer_name") ?? "").trim();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await updatePolicyInsurer(policy.policy_number, insurerName);
      setPolicies((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice(`${updated.insurer_name} saved for policy ${updated.policy_number}.`);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not update the policy company.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const familySizeText = String(form.get("family_size") ?? "");
    const profile: ProfileUpdate = {
      full_name: String(form.get("full_name") ?? "").trim(),
      phone_number: String(form.get("phone_number") ?? "").trim(),
      age_band: String(form.get("age_band") ?? "") || null,
      region: String(form.get("region") ?? "").trim() || null,
      family_size: familySizeText ? Number(familySizeText) : null,
    };
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateProfile(profile);
      setUser(updated);
      setNotice("Your profile was updated.");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not update your profile.",
      );
    } finally {
      setSaving(false);
    }
  }

  function toggleRecommendationType(type: InsuranceType) {
    setRecommendationTypes((current) =>
      current.includes(type)
        ? current.filter((value) => value !== type)
        : [...current, type],
    );
    setRecommendation(null);
    setShowInsurerDirectory(false);
  }

  async function requestRecommendations() {
    if (!selectedProvider) return;
    const selectedTypes = [...recommendationTypes];
    setRecommending(true);
    setError("");
    setRecommendation(null);
    setShowInsurerDirectory(true);
    try {
      const result = await getInsuranceRecommendations(
        selectedTypes,
        recommendationConsent,
        selectedProvider,
      );
      setRecommendation(result);
      if (result.token_usage) setTokenUsage(result.token_usage);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Could not get insurance suggestions.",
      );
    } finally {
      setRecommending(false);
    }
  }

  if (!authReady) {
    return (
      <main className="app-shell">
        <div className="loading-screen" role="status">Opening your ClaimGuard account…</div>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="auth-page">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">CG</span>
          <div>
            <p className="eyebrow">YOUR INSURANCE DASHBOARD</p>
            <h1>ClaimGuard</h1>
          </div>
        </div>
        <section className="auth-card" aria-labelledby="auth-title">
          <p className="eyebrow">PRIVATE CLAIMS WORKSPACE</p>
          <h2 id="auth-title">
            {authMode === "login" ? "Welcome back" : "Create your account"}
          </h2>
          <p className="muted">
            Keep the claims and policies you add to ClaimGuard together in one
            private dashboard.
          </p>
          <div className="auth-tabs" role="tablist" aria-label="Account options">
            <button
              type="button"
              role="tab"
              aria-selected={authMode === "login"}
              className={authMode === "login" ? "active" : ""}
              onClick={() => {
                setAuthMode("login");
                setError("");
              }}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={authMode === "register"}
              className={authMode === "register" ? "active" : ""}
              onClick={() => {
                setAuthMode("register");
                setError("");
              }}
            >
              Create account
            </button>
          </div>
          <form className="auth-form" onSubmit={submitAuth}>
            {authMode === "register" && (
              <label>
                Full name
                <input
                  name="full_name"
                  autoComplete="name"
                  minLength={2}
                  maxLength={200}
                  placeholder="Your full name"
                  required
                />
              </label>
            )}
            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                maxLength={254}
                placeholder="you@example.com"
                required
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                autoComplete={authMode === "register" ? "new-password" : "current-password"}
                minLength={authMode === "register" ? 10 : undefined}
                maxLength={128}
                placeholder={authMode === "register" ? "At least 10 characters" : "Your password"}
                required
              />
            </label>
            <button className="button-primary auth-submit" type="submit" disabled={loading}>
              {loading
                ? "Please wait..."
                : authMode === "login"
                  ? "Sign in securely"
                  : "Create account"}
            </button>
          </form>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <p className="auth-footnote">
            Your account shows only claims you add to ClaimGuard. It does not
            automatically retrieve records from insurance companies.
          </p>
        </section>
      </main>
    );
  }

  if (showBilling) {
    return (
      <BillingPage
        currentPlan={user.plan_tier}
        onBack={() => {
          setShowBilling(false);
          setError("");
        }}
      />
    );
  }

  return (
    <main className="app-shell">
      <header className="portal-header">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">CG</span>
          <div>
            <p className="eyebrow">YOUR INSURANCE DASHBOARD</p>
            <h1>ClaimGuard</h1>
          </div>
        </div>
        <div className="account-actions">
          <span className="account-greeting">Hello, {user.full_name}</span>
          <button
            type="button"
            className="button-secondary"
            onClick={() => void signOut()}
            disabled={signingOut}
          >
            {signingOut ? "Signing out..." : "Sign out"}
          </button>
        </div>
      </header>

      <section className="portal-hero">
        <div>
          <p className="eyebrow">PERSONAL CLAIMS OVERVIEW</p>
          <h2>Your insurance, organized.</h2>
          <p>
            Keep health, bike, car, home, and other insurance claims and
            policies together in one place.
          </p>
        </div>
        <div className="privacy-note">
          <strong>Private to your account</strong>
          <span>Only claims and policies you add to ClaimGuard are shown here.</span>
        </div>
      </section>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {notice && <div className="alert alert-success" role="status">{notice}</div>}

      <section className="profile-panel">
        <div className="section-title-row">
          <div>
            <p className="eyebrow">YOUR DETAILS</p>
            <h3>Personal profile</h3>
          </div>
          <span className="profile-private-label">Private to your account</span>
        </div>
        <form className="profile-form" onSubmit={saveProfile}>
          <label>
            Full name
            <input name="full_name" defaultValue={user.full_name} minLength={2} maxLength={200} required />
          </label>
          <label>
            Email address
            <input value={user.email} readOnly aria-readonly="true" />
          </label>
          <label>
            Phone number
            <input name="phone_number" type="tel" required minLength={7} maxLength={24} defaultValue={user.phone_number ?? ""} placeholder="Your contact number" />
          </label>
          <label>
            Age range <span className="optional">Optional</span>
            <select name="age_band" defaultValue={user.age_band ?? ""}>
              <option value="">Select age range</option>
              {AGE_BANDS.map(([value, label]) => (
                <option value={value} key={value}>{label}</option>
              ))}
            </select>
          </label>
          <label>
            State or region <span className="optional">Optional</span>
            <input name="region" defaultValue={user.region ?? ""} maxLength={100} placeholder="For example, Maharashtra" />
          </label>
          <label>
            Family members to cover <span className="optional">Optional</span>
            <input name="family_size" type="number" min={1} max={20} defaultValue={user.family_size ?? ""} />
          </label>
          <button className="button-secondary" type="submit" disabled={saving}>
            {saving ? "Saving profile..." : "Save profile"}
          </button>
        </form>
        <p className="profile-privacy-copy">
          Your name, email, and phone number are not sent to AI providers.
        </p>
      </section>

      <section className="summary-grid portal-summary" aria-label="Your insurance summary">
        <article className="summary-card">
          <span className="summary-icon icon-blue" aria-hidden="true">▤</span>
          <div><p>My claims</p><strong>{claims.length}</strong></div>
        </article>
        <article className="summary-card">
          <span className="summary-icon icon-amber" aria-hidden="true">◷</span>
          <div><p>Awaiting review</p><strong>{pendingCount}</strong></div>
        </article>
        <article className="summary-card">
          <span className="summary-icon icon-purple" aria-hidden="true">⌂</span>
          <div><p>My policies</p><strong>{policies.length}</strong></div>
        </article>
        <article className="summary-card">
          <span className="summary-icon icon-green" aria-hidden="true">!</span>
          <div><p>Needs attention</p><strong>{flaggedCount}</strong></div>
        </article>
      </section>

      <section className="recommendation-panel">
        <div className="section-title-row">
          <div>
            <p className="eyebrow">OPTIONAL AI GUIDANCE</p>
            <h3>Explore insurance options</h3>
          </div>
          <span className="recommendation-tag">Not an insurance quote</span>
        </div>
        <p className="recommendation-intro">
          Choose what you want to explore. Suggestions are general guidance,
          not confirmation of existing cover or a recommendation to buy a
          specific policy.
        </p>
        <div className="recommendation-type-list">
          {INSURANCE_TYPES.filter((type) => type.value !== "other").map((type) => (
            <label className="recommendation-type" key={type.value}>
              <input
                type="checkbox"
                checked={recommendationTypes.includes(type.value)}
                onChange={() => toggleRecommendationType(type.value)}
              />
              <span>{type.label}</span>
            </label>
          ))}
        </div>
        {tokenUsage && (
          <section
            className={`token-usage-panel ${tokenUsage.remaining_tokens === 0 ? "exhausted" : ""}`}
            aria-label="Monthly AI token usage"
          >
            <div className="token-usage-heading">
              <div>
                <p className="eyebrow">MONTHLY AI TOKENS</p>
                <strong>
                  {tokenUsage.used_tokens.toLocaleString()} of{" "}
                  {tokenUsage.token_limit.toLocaleString()} used
                </strong>
                <span>
                  {user.plan_tier.charAt(0).toUpperCase() + user.plan_tier.slice(1)} plan
                </span>
              </div>
              {user.plan_tier !== "pro" && (
                <button
                  type="button"
                  className="token-upgrade-button"
                  onClick={() => {
                    setError("");
                    setShowBilling(true);
                  }}
                  aria-label="Upgrade account"
                >
                  <span aria-hidden="true">↑</span>
                  Paid plans
                </button>
              )}
            </div>
            <div
              className="token-usage-track"
              role="progressbar"
              aria-label="Monthly token usage"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.min(
                100,
                Math.round((tokenUsage.used_tokens / tokenUsage.token_limit) * 100),
              )}
            >
              <div
                style={{
                  width: `${Math.min(
                    100,
                    (tokenUsage.used_tokens / tokenUsage.token_limit) * 100,
                  )}%`,
                }}
              />
            </div>
            <p className="token-usage-caption">
              {tokenUsage.remaining_tokens.toLocaleString()} remaining · resets{" "}
              {formatDate(tokenUsage.resets_at)}
            </p>
            <p className="token-usage-note">
              Usage is per account. Provider-reported when available; otherwise
              estimated.
            </p>
            {tokenUsage.remaining_tokens === 0 && (
              <p className="token-limit-reached" role="status">
                You’ve used all AI tokens for this month.
                {user.plan_tier === "pro"
                  ? " Your quota resets next month."
                  : " Paid plans require payment; secure checkout is not available yet."}
              </p>
            )}
          </section>
        )}
        <section className="provider-key-panel" aria-label="AI provider API key status">
          <div className="provider-key-heading">
            <div>
              <p className="eyebrow">AI PROVIDER CONNECTIONS</p>
              <h4>API key status</h4>
            </div>
            <button
              type="button"
              className="button-secondary"
              onClick={() => void checkProviderKeys()}
              disabled={checkingProviderStatuses}
            >
              {checkingProviderStatuses ? "Checking..." : "Check API keys"}
            </button>
          </div>
          <p className="provider-key-explanation">
            Keys are never displayed here. Checks verify provider authentication
            only; they do not send your profile or claim information.
          </p>
          <div className="provider-key-grid">
            {providerStatuses.map((provider) => (
              <article className="provider-key-card" key={provider.provider}>
                <div className="provider-result-top">
                  <strong>{providerLabel(provider.provider)}</strong>
                  <span className={`provider-status status-${provider.status}`}>
                    {providerStatusLabel(provider.status)}
                  </span>
                </div>
                <span className="provider-model">{provider.model}</span>
                <span className="provider-key-name">{provider.api_key_env}</span>
                {provider.message && (
                  <p className="provider-key-note">{provider.message}</p>
                )}
              </article>
            ))}
          </div>
          <p className="provider-key-explanation">
            A working API key may still lack access to the configured model or
            have provider quota limits.
          </p>
        </section>
        <label className="provider-selection">
          AI provider for this request
          <select
            value={selectedProvider}
            onChange={(event) => {
              const provider = providerStatuses.find(
                (item) => item.provider === event.target.value,
              );
              setSelectedProvider(provider?.provider ?? "");
            }}
            required
          >
            <option value="">Choose a configured provider</option>
            {providerStatuses.map((provider) => (
              <option
                key={provider.provider}
                value={provider.provider}
                disabled={
                  !provider.key_configured || provider.status === "not_working"
                }
              >
                {providerLabel(provider.provider)} ·{" "}
                {providerStatusLabel(provider.status)} · {provider.model}
              </option>
            ))}
          </select>
          <span>
            Only the selected provider will receive this request. Check API keys
            above to verify provider authentication first.
          </span>
        </label>
        <label className="recommendation-consent">
          <input
            type="checkbox"
            checked={recommendationConsent}
            onChange={(event) => setRecommendationConsent(event.target.checked)}
          />
          <span>
            For AI suggestions, I agree to send my selected insurance types and broad profile
            categories (age range, state/region, family size, and insurance
            categories already added here) to one AI provider for suggestions.
            My name, email, phone number, policy numbers, claim details, Aadhaar,
            and PAN are not sent. Browsing insurer links does not send any data.
          </span>
        </label>
        <div className="recommendation-actions">
          <button
            type="button"
            className="button-primary recommendation-button"
            onClick={() => void requestRecommendations()}
            disabled={
              recommending ||
              !recommendationConsent ||
              !selectedProviderCanRun ||
              recommendationTypes.length === 0 ||
              tokenUsage?.remaining_tokens === 0
            }
          >
            {recommending ? "Preparing suggestions..." : "Get AI suggestions"}
          </button>
          <button
            type="button"
            className="insurer-directory-button"
            onClick={() => setShowInsurerDirectory((visible) => !visible)}
            disabled={recommendationTypes.length === 0}
            aria-expanded={showInsurerDirectory}
          >
            {showInsurerDirectory ? "Hide insurer links" : "Browse insurer links"}
          </button>
        </div>
        {recommendation && (
          <div
            className={`recommendation-result ${recommendation.status === "success" ? "recommendation-success" : "recommendation-error"}`}
            aria-live="polite"
          >
            <div className="recommendation-result-heading">
              <strong>
                {recommendation.status === "success"
                  ? "Your insurance comparison guide"
                  : recommendation.status === "not_configured"
                    ? "Suggestions unavailable"
                    : recommendation.status === "quota_exceeded"
                      ? "Monthly token limit reached"
                      : recommendation.status === "insufficient_tokens"
                        ? "Not enough tokens for another request"
                      : `Provider issue${recommendation.provider ? ` · ${recommendation.provider}` : ""}`}
              </strong>
              {recommendation.provider && recommendation.status === "success" && (
                <span>
                  Generated with {providerLabel(recommendation.provider)}
                  {recommendation.model ? ` · ${recommendation.model}` : ""}
                </span>
              )}
              {recommendation.tokens_used_this_request !== null && (
                <span>
                  This request used{" "}
                  {recommendation.token_usage_is_estimated ? "~" : ""}
                  {recommendation.tokens_used_this_request.toLocaleString()} tokens
                </span>
              )}
            </div>
            {recommendation.suggestions && (
              <RecommendationContent text={recommendation.suggestions} />
            )}
            {recommendation.message && (
              <p className="recommendation-text">{recommendation.message}</p>
            )}
            <p className="recommendation-disclaimer">{recommendation.disclaimer}</p>
          </div>
        )}
        {showInsurerDirectory && recommendationTypes.length > 0 && (
          <InsurerDirectory insuranceTypes={recommendationTypes} />
        )}
      </section>

      <section className="insurance-types-section" aria-label="Filter by insurance type">
        <div className="section-title-row">
          <div>
            <p className="eyebrow">YOUR COVER</p>
            <h3>Insurance types</h3>
          </div>
          <button
            type="button"
            className="text-button"
            onClick={() => setInsuranceFilter("all")}
          >
            View all claims
          </button>
        </div>
        <div className="insurance-type-grid">
          {INSURANCE_TYPES.map((type) => {
            const count = claims.filter((claim) => claim.insurance_type === type.value).length;
            return (
              <button
                type="button"
                className={`insurance-type-card ${insuranceFilter === type.value ? "selected" : ""}`}
                key={type.value}
                onClick={() => setInsuranceFilter(type.value)}
              >
                <span className={`insurance-type-icon insurance-${type.value}`} aria-hidden="true">
                  {type.icon}
                </span>
                <span className="insurance-type-copy">
                  <strong>{type.label}</strong>
                  <small>{count} {count === 1 ? "claim" : "claims"}</small>
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <section className="workspace-grid portal-workspace">
        <div className="claims-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">CLAIM ACTIVITY</p>
              <h3>{insuranceFilter === "all" ? "My claims" : `${insuranceLabel(insuranceFilter)} claims`}</h3>
            </div>
            <button
              type="button"
              className="button-secondary"
              onClick={() => void refreshDashboard()}
              disabled={loading}
            >
              {loading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
          <p className="claim-status-note">
            Claims show the status recorded for them. ClaimGuard does not
            automatically sync claim updates from insurers.
          </p>
          {loading && claims.length === 0 ? (
            <div className="empty-state">Loading your claims…</div>
          ) : visibleClaims.length === 0 ? (
            <div className="empty-state">
              <span className="empty-icon" aria-hidden="true">▤</span>
              <strong>{claims.length ? "No claims in this category" : "No claims added yet"}</strong>
              <p>
                {claims.length
                  ? "Choose another insurance type or view all claims."
                  : "Add a claim using the form. It will appear here for you to track."}
              </p>
            </div>
          ) : (
            <div className="claim-list">
              {visibleClaims.map((claim) => (
                <article className="claim-item" key={claim.id}>
                  <div className="claim-main">
                    <div className="claim-avatar" aria-hidden="true">
                      {INSURANCE_TYPES.find((type) => type.value === claim.insurance_type)?.icon ?? "◇"}
                    </div>
                    <div className="claim-identity">
                      <strong>
                        {claim.policy_insurer_name ??
                          `${insuranceLabel(claim.insurance_type)} insurance`}
                      </strong>
                      <span>
                        {insuranceLabel(claim.insurance_type)} ·{" "}
                        {claim.external_claim_id || `Claim #${claim.id}`}
                      </span>
                    </div>
                    <div className="claim-amount">
                      <strong>{formatAmount(claim.claimed_amount)}</strong>
                      <span>{formatDate(claim.incident_date)}</span>
                    </div>
                    <span
                      className={`status-pill ${claim.status === "COMPLETED" ? "status-completed" : ""}`}
                    >
                      {claimStatusLabel(claim.status)}
                    </span>
                  </div>
                  <div className="claim-detail">
                    <span>{claim.injury_or_damage_type || "Claim details not provided"}</span>
                    <span>Added {new Date(claim.created_at).toLocaleDateString()}</span>
                  </div>
                  {claim.review_reasons.length > 0 && (
                    <div className="reason-list" aria-label="Claim notes">
                      {claim.review_reasons.map((reason) => (
                        <span className="reason-tag" key={`${claim.id}-${reason}`}>
                          {formatReason(reason)}
                        </span>
                      ))}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </div>

        <aside className="intake-panel">
          <div className="entry-tabs" role="tablist" aria-label="Manage your insurance">
            <button
              type="button"
              role="tab"
              aria-selected={entryTab === "claim"}
              className={entryTab === "claim" ? "active" : ""}
              onClick={() => setEntryTab("claim")}
            >
              Add claim
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={entryTab === "policy"}
              className={entryTab === "policy" ? "active" : ""}
              onClick={() => setEntryTab("policy")}
            >
              Add policy
            </button>
          </div>

          {entryTab === "claim" ? (
            <>
            <section className="claim-assistant-panel" aria-label="AI-assisted claim intake">
              <div className="form-heading">
                <p className="eyebrow">OPTIONAL AI-ASSISTED INTAKE</p>
                <h3>Prepare a claim draft</h3>
                <p className="muted">
                  Paste a short description. The app redacts common identifiers,
                  then asks two different providers to extract and independently
                  verify fields. Nothing is saved automatically.
                </p>
              </div>
              <label>
                Claim text
                <textarea
                  value={claimSourceText}
                  maxLength={8000}
                  rows={5}
                  onChange={(event) => {
                    setClaimSourceText(event.target.value);
                    setClaimAssistanceResult(null);
                  }}
                  placeholder="Describe what happened, when, and the claimed amount. Do not include full medical records or unnecessary sensitive details."
                />
                <span className="field-help">
                  Include what happened, when it happened, and the damage or amount.
                  Minimum 20 characters.
                </span>
                <span
                  className={`claim-text-counter ${claimSourceText.trim().length < 20 ? "needs-more" : "ready"}`}
                  aria-live="polite"
                >
                  {claimSourceText.trim().length}/20 minimum characters
                </span>
              </label>
              <label>
                Claim insurance type
                <select
                  value={claimFormValues.insurance_type}
                  onChange={(event) => {
                    setClaimFormValues((current) => ({
                      ...current,
                      insurance_type: event.target.value as InsuranceType,
                    }));
                    setClaimAssistanceResult(null);
                  }}
                >
                  {INSURANCE_TYPES.map((type) => (
                    <option value={type.value} key={type.value}>{type.label}</option>
                  ))}
                </select>
              </label>
              <label>
                Primary AI provider
                <select
                  value={claimPrimaryProvider}
                  onChange={(event) =>
                    setClaimPrimaryProvider(event.target.value as ProviderName | "")
                  }
                >
                  <option value="">Choose primary provider</option>
                  {providerStatuses.map((provider) => (
                    <option
                      key={provider.provider}
                      value={provider.provider}
                      disabled={
                        !provider.key_configured ||
                        provider.status === "not_working"
                      }
                    >
                      {providerLabel(provider.provider)} · {provider.model}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Independent verification provider
                <select
                  value={claimVerifierProvider}
                  onChange={(event) =>
                    setClaimVerifierProvider(event.target.value as ProviderName | "")
                  }
                >
                  <option value="">Choose a different provider</option>
                  {providerStatuses.map((provider) => (
                    <option
                      key={provider.provider}
                      value={provider.provider}
                      disabled={
                        !provider.key_configured ||
                        provider.status === "not_working" ||
                        provider.provider === claimPrimaryProvider
                      }
                    >
                      {providerLabel(provider.provider)} · {provider.model}
                    </option>
                  ))}
                </select>
              </label>
              <label className="recommendation-consent">
                <input
                  type="checkbox"
                  checked={claimAiConsent}
                  onChange={(event) => setClaimAiConsent(event.target.checked)}
                />
                <span>
                  I explicitly consent to send this claim text, after automatic
                  redaction, to both selected AI providers. Redaction may miss
                  identifiers; the text can contain sensitive claim information.
                  I will review the result and will not use it as an insurer decision.
                </span>
              </label>
              <p className="claim-assistant-privacy">
                Text is not stored in the audit log. Only workflow stages, provider
                names, validation results, token usage, and safe error metadata are
                retained. No automatic truncation is performed.
              </p>
              <button
                type="button"
                className="button-secondary"
                onClick={() => void requestClaimAssistance()}
                disabled={
                  assistingClaim ||
                  !claimAiConsent ||
                  claimSourceText.trim().length < 20 ||
                  !claimProvidersCanRun ||
                  tokenUsage?.remaining_tokens === 0
                }
              >
                {assistingClaim ? "Verifying with both providers..." : "Prepare and verify draft"}
              </button>
              {claimSourceText.trim().length < 20 && (
                <p className="field-validation" role="status">
                  Add at least {20 - claimSourceText.trim().length} more character
                  {20 - claimSourceText.trim().length === 1 ? "" : "s"} to enable AI draft preparation.
                </p>
              )}
              {claimSourceText.trim().length >= 20 && !claimProvidersCanRun && (
                <p className="field-validation" role="status">
                  Select two configured providers, then use “Check API keys” above.
                  Both providers must be available and different.
                </p>
              )}
              {claimAssistantError && (
                <p className="field-validation claim-assistant-error" role="alert">
                  {claimAssistantError} Check the provider status above and try again.
                </p>
              )}
              {claimAssistanceResult && (
                <div
                  className={`claim-assistant-result ${claimAssistanceResult.status === "verified_for_user_review" ? "verified" : ""}`}
                  role="status"
                  aria-live="polite"
                >
                  <strong>
                    {claimAssistanceResult.status === "verified_for_user_review"
                      ? "Verified draft ready for your review"
                      : claimAssistanceResult.status === "needs_human_review"
                        ? "Human review required"
                        : claimAssistanceResult.status === "insufficient_tokens"
                          ? "Monthly token budget is insufficient"
                          : claimAssistanceResult.status === "not_configured"
                            ? "Provider not configured"
                            : "AI draft unavailable"}
                  </strong>
                  <p>{claimAssistanceResult.message}</p>
                  {claimAssistanceResult.verification && (
                    <p>
                      Independent check:{" "}
                      {claimAssistanceResult.verification.agreed
                        ? "agreement"
                        : "disagreement"}
                      {claimAssistanceResult.verification.conflicting_fields.length
                        ? ` · fields to review: ${claimAssistanceResult.verification.conflicting_fields.join(", ")}`
                        : ""}
                    </p>
                  )}
                  {claimAssistanceResult.tokens_used_this_request > 0 && (
                    <p>
                      {claimAssistanceResult.token_usage_is_estimated ? "About " : ""}
                      {claimAssistanceResult.tokens_used_this_request.toLocaleString()} tokens used
                      {claimAssistanceResult.estimated_cost_usd
                        ? ` · estimated $${claimAssistanceResult.estimated_cost_usd}`
                        : " · cost estimate unavailable until provider pricing is configured"}
                    </p>
                  )}
                  <p className="recommendation-disclaimer">
                    {claimAssistanceResult.disclaimer}
                  </p>
                  {claimAssistanceResult.draft && (
                    <button
                      type="button"
                      className="button-primary"
                      onClick={applyClaimDraft}
                    >
                      Copy draft into form for my review
                    </button>
                  )}
                </div>
              )}
            </section>
            <form className="entry-form" onSubmit={submitClaim}>
              <div className="form-heading">
                <p className="eyebrow">CLAIM DETAILS</p>
                <h3>Add an insurance claim</h3>
                <p className="muted">This claim will be saved to your account.</p>
              </div>
              <label>
                Insurance type
                <select
                  name="insurance_type"
                  value={claimFormValues.insurance_type}
                  onChange={(event) =>
                    setClaimFormValues((current) => ({
                      ...current,
                      insurance_type: event.target.value as InsuranceType,
                    }))
                  }
                  required
                >
                  {INSURANCE_TYPES.map((type) => (
                    <option value={type.value} key={type.value}>{type.label}</option>
                  ))}
                </select>
              </label>
              <label>
                Link a policy <span className="optional">Optional</span>
                <select name="policy_number" defaultValue="">
                  <option value="">No policy selected</option>
                  {policies.map((policy) => (
                    <option value={policy.policy_number} key={policy.id}>
                      {policy.insurer_name || insuranceLabel(policy.insurance_type)} ·{" "}
                      {policy.policy_number}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Claim reference <span className="optional">Optional</span>
                <input name="external_claim_id" maxLength={100} placeholder="Reference from your insurer" />
              </label>
              <div className="form-row">
                <label>
                  Incident date
                  <input
                    name="incident_date"
                    type="date"
                    value={claimFormValues.incident_date}
                    onChange={(event) =>
                      setClaimFormValues((current) => ({
                        ...current,
                        incident_date: event.target.value,
                      }))
                    }
                  />
                </label>
                <label>
                  Claim amount
                  <input
                    name="claimed_amount"
                    type="number"
                    min="0.01"
                    step="0.01"
                    placeholder="0.00"
                    value={claimFormValues.claimed_amount}
                    onChange={(event) =>
                      setClaimFormValues((current) => ({
                        ...current,
                        claimed_amount: event.target.value,
                      }))
                    }
                  />
                </label>
              </div>
              <label>
                What happened?
                <textarea
                  name="injury_or_damage_type"
                  maxLength={500}
                  rows={3}
                  placeholder="Briefly describe the claim"
                  value={claimFormValues.injury_or_damage_type}
                  onChange={(event) =>
                    setClaimFormValues((current) => ({
                      ...current,
                      injury_or_damage_type: event.target.value,
                    }))
                  }
                />
              </label>
              <button className="button-primary" type="submit" disabled={saving}>
                {saving ? "Saving claim..." : "Save claim"}
              </button>
            </form>
            </>
          ) : (
            <form className="entry-form" onSubmit={submitPolicy}>
              <div className="form-heading">
                <p className="eyebrow">YOUR COVER</p>
                <h3>Add an insurance policy</h3>
                <p className="muted">Policy information is visible only in your account.</p>
              </div>
              <label>
                Insurance type
                <select
                  name="insurance_type"
                  value={policyInsuranceType}
                  onChange={(event) => {
                    const newType = event.target.value as InsuranceType;
                    setPolicyInsuranceType(newType);
                    setPolicyInsurerSelection("");
                  }}
                  required
                >
                  {INSURANCE_TYPES.map((type) => (
                    <option value={type.value} key={type.value}>{type.label}</option>
                  ))}
                </select>
              </label>
              <label>
                Insurance company
                <select
                  value={policyInsurerSelection}
                  onChange={(event) => setPolicyInsurerSelection(event.target.value)}
                  required
                >
                  <option value="">Choose a company</option>
                  {(insurerDirectory[policyInsuranceType] ?? []).map((insurer) => (
                    <option value={insurer.name} key={insurer.name}>
                      {insurer.name}
                    </option>
                  ))}
                  <option value="__other__">Other / not listed</option>
                </select>
              </label>
              {policyInsurerSelection === "__other__" && (
                <label>
                  Company name
                  <input
                    name="custom_insurer_name"
                    maxLength={150}
                    placeholder="Enter the insurer name"
                    required
                  />
                </label>
              )}
              <label>
                Policy number
                <input name="policy_number" maxLength={64} placeholder="Your policy number" required />
              </label>
              <label>
                Coverage limit
                <input name="coverage_limit" type="number" min="0.01" step="0.01" placeholder="100000.00" required />
              </label>
              <div className="form-row">
                <label>
                  Valid from
                  <input name="valid_from" type="date" required />
                </label>
                <label>
                  Valid until
                  <input name="valid_until" type="date" required />
                </label>
              </div>
              <label className="checkbox-label">
                <input name="active" type="checkbox" defaultChecked />
                Policy is active
              </label>
              <button className="button-primary" type="submit" disabled={saving}>
                {saving ? "Saving policy..." : "Save policy"}
              </button>
            </form>
          )}
        </aside>
      </section>

      <section className="policies-panel">
        <div className="section-title-row">
          <div>
            <p className="eyebrow">POLICY LIST</p>
            <h3>My policies</h3>
          </div>
          <button
            type="button"
            className="text-button"
            onClick={() => setEntryTab("policy")}
          >
            + Add policy
          </button>
        </div>
        {policies.length === 0 ? (
          <p className="empty-policies">
            No policies have been added to this account yet. This does not check
            or rule out insurance held with an insurer.
          </p>
        ) : (
          <div className="policy-list">
            {policies.map((policy) => (
              <article className="policy-card" key={policy.id}>
                <span className={`insurance-type-icon insurance-${policy.insurance_type}`} aria-hidden="true">
                  {INSURANCE_TYPES.find((type) => type.value === policy.insurance_type)?.icon ?? "◇"}
                </span>
                <div className="policy-card-copy">
                  <strong>{policy.insurer_name || "Insurer not specified"}</strong>
                  {policy.insurer_name?.startsWith("Sample: ") && (
                    <small className="policy-sample-note">
                      Sample company · update to your actual insurer
                    </small>
                  )}
                  <span>{policy.policy_number}</span>
                  <small>
                    {insuranceLabel(policy.insurance_type)} · Valid{" "}
                    {formatDate(policy.valid_from)} – {formatDate(policy.valid_until)}
                  </small>
                </div>
                <details className="policy-insurer-details">
                  <summary>
                    {policy.insurer_name ? "Edit company" : "Set company"}
                  </summary>
                  <form
                    className="policy-insurer-form"
                    onSubmit={(event) => void savePolicyInsurer(policy, event)}
                  >
                    <input
                      name="insurer_name"
                      maxLength={150}
                      placeholder="Enter the actual insurer name"
                      aria-label={`Company for policy ${policy.policy_number}`}
                      defaultValue={policyInsurerName(policy)}
                      required
                    />
                    <button
                      type="submit"
                      className="policy-portal-button"
                      disabled={saving}
                    >
                      Save
                    </button>
                  </form>
                </details>
                {policyPortalUrl(policy) && (
                  <a
                    className="policy-portal-button"
                    href={policyPortalUrl(policy)}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open portal
                  </a>
                )}
                <span className={`policy-state ${policy.active ? "policy-active" : "policy-inactive"}`}>
                  {policy.active ? "Active" : "Inactive"}
                </span>
              </article>
            ))}
          </div>
        )}
      </section>

      <footer className="workspace-footer">
        <span>ClaimGuard</span>
        <span>Your information is separated by account.</span>
        <button
          type="button"
          className="text-button"
          onClick={() => void signOut()}
          disabled={signingOut}
        >
          Sign out
        </button>
      </footer>
    </main>
  );
}

export default App;
