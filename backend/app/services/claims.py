from app.models.claim import Claim, ClaimStatus
from app.models.policy import Policy
from app.schemas.claim import ClaimCreate


def build_claim(
    submission: ClaimCreate,
    policy: Policy | None,
    *,
    user_id: int,
    claimant_name: str,
) -> Claim:
    missing_info_flags = list(submission.missing_info_flags)
    for field in (
        "incident_date",
        "claimed_amount",
        "injury_or_damage_type",
    ):
        if getattr(submission, field) is None:
            missing_info_flags.append(field.upper())
    if submission.policy_number is None:
        missing_info_flags.append("POLICY_NUMBER")

    review_reasons = []
    if policy is not None and not policy.active:
        review_reasons.append("POLICY_INACTIVE")
    if (
        policy is not None
        and submission.incident_date is not None
        and not policy.valid_from <= submission.incident_date <= policy.valid_until
    ):
        review_reasons.append("INCIDENT_OUTSIDE_POLICY_PERIOD")
    if (
        policy is not None
        and submission.claimed_amount is not None
        and submission.claimed_amount > policy.coverage_limit
    ):
        review_reasons.append("CLAIM_EXCEEDS_COVERAGE_LIMIT")
    if missing_info_flags:
        review_reasons.append("MISSING_INFORMATION")
    if submission.contradiction_flags:
        review_reasons.append("CONTRADICTORY_INFORMATION")
    if submission.policy_number is not None and policy is None:
        review_reasons.append("POLICY_NOT_FOUND")

    return Claim(
        user_id=user_id,
        external_claim_id=submission.external_claim_id,
        insurance_type=submission.insurance_type.value,
        policy_id=policy.id if policy is not None else None,
        claimant_name=claimant_name,
        incident_date=submission.incident_date,
        claimed_amount=submission.claimed_amount,
        injury_or_damage_type=submission.injury_or_damage_type,
        missing_info_flags=list(dict.fromkeys(missing_info_flags)),
        contradiction_flags=submission.contradiction_flags,
        review_reasons=review_reasons,
        status=ClaimStatus.PENDING_REVIEW,
    )
