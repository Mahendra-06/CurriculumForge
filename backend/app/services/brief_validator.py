import re

from app.schemas.brief import DesignBrief
from app.schemas.curriculum import ConsistencyIssue


def validate_design_brief(brief: DesignBrief) -> list[ConsistencyIssue]:
    """Validate structural and pedagogical consistency of a DesignBrief."""
    issues: list[ConsistencyIssue] = []

    # 1. Evaluation weights must total 100
    internal = brief.evaluation.internal_weight.value
    external = brief.evaluation.external_weight.value
    if internal + external != 100:
        issues.append(
            ConsistencyIssue(
                section="evaluation",
                severity="error",
                message=f"Evaluation weights ({internal}% + {external}%) must total 100%.",
            )
        )

    # 2. Credits vs L-T-P check for university preset
    if brief.preset == "university":
        ltp_str = brief.credits_hours.ltp.value.strip()
        match = re.fullmatch(r"(\d+)-(\d+)-(\d+)", ltp_str)
        if match:
            l_hrs, t_hrs, p_hrs = map(int, match.groups())
            expected_credits = l_hrs + t_hrs + (p_hrs / 2.0)
            actual_credits = brief.credits_hours.credits.value
            if abs(expected_credits - actual_credits) > 1.0:
                issues.append(
                    ConsistencyIssue(
                        section="credits_hours",
                        severity="warning",
                        message=(
                            f"Credits ({actual_credits}) may not match L-T-P {ltp_str} "
                            f"(expected ~{expected_credits:.1f})."
                        ),
                    )
                )

    # 3. Teaching + exam weeks vs duration_weeks
    t_weeks = brief.credits_hours.teaching_weeks.value
    e_weeks = brief.credits_hours.exam_weeks.value
    dur_weeks = brief.credits_hours.duration_weeks.value
    if t_weeks + e_weeks > dur_weeks:
        issues.append(
            ConsistencyIssue(
                section="credits_hours",
                severity="warning",
                message=(
                    f"Teaching ({t_weeks}w) + exam ({e_weeks}w) weeks exceed "
                    f"duration ({dur_weeks}w)."
                ),
            )
        )

    # 4. Outcomes mapped to units & no duplicate topics across units
    outcome_ids = {o.id for o in brief.outcomes_section.outcomes.value}
    mapped_outcomes: set[str] = set()
    seen_topics: dict[str, str] = {}

    for unit in brief.units.value:
        for oid in unit.outcome_ids:
            if oid in outcome_ids:
                mapped_outcomes.add(oid)
        for topic in unit.topics:
            key = topic.strip().lower()
            if not key:
                continue
            if key in seen_topics and seen_topics[key] != unit.id:
                issues.append(
                    ConsistencyIssue(
                        section="units",
                        severity="warning",
                        message=(
                            f"Topic '{topic}' appears in both {seen_topics[key]} and {unit.id}."
                        ),
                    )
                )
            else:
                seen_topics[key] = unit.id

    for oid in outcome_ids:
        if oid not in mapped_outcomes:
            issues.append(
                ConsistencyIssue(
                    section="outcomes_section",
                    severity="error",
                    message=f"Outcome {oid} is not mapped to any unit.",
                )
            )

    return issues
