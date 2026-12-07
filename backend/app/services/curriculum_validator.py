from app.schemas.curriculum import (
    ConsistencyIssue,
    ConsistencyReport,
    CurriculumContent,
)


def check_curriculum_consistency(
    curriculum: CurriculumContent,
    expected_weeks: int,
    expected_hours_per_week: int,
    expected_unit_titles: list[str] | None = None,
) -> ConsistencyReport:
    """Run programmatic structural and coverage checks on a curriculum."""
    issues: list[ConsistencyIssue] = []

    # 1. Week count must equal requested duration
    if len(curriculum.schedule) != expected_weeks:
        issues.append(
            ConsistencyIssue(
                section="schedule",
                severity="error",
                message=(f"Schedule has {len(curriculum.schedule)} weeks, expected {expected_weeks}."),
            )
        )
    else:
        week_nums = [item.week for item in curriculum.schedule]
        if week_nums != list(range(1, expected_weeks + 1)):
            issues.append(
                ConsistencyIssue(
                    section="schedule",
                    severity="error",
                    message="Schedule week numbers must be sequential starting at 1.",
                )
            )

    # 2. Total unit hours within +/- 25% tolerance of expected total hours
    expected_total_hours = expected_weeks * expected_hours_per_week
    actual_total_hours = sum(u.hours for u in curriculum.units)
    if expected_total_hours > 0:
        ratio = actual_total_hours / expected_total_hours
        if ratio < 0.75 or ratio > 1.25:
            issues.append(
                ConsistencyIssue(
                    section="units",
                    severity="warning",
                    message=(
                        f"Total unit hours ({actual_total_hours:.1f}h) differs from "
                        f"expected {expected_total_hours}h by more than 25%."
                    ),
                )
            )

    # 3. Valid ID sets
    outcome_ids = {o.id for o in curriculum.outcomes}
    unit_ids = {u.id for u in curriculum.units}

    # 4. Every unit maps to at least one valid outcome; no duplicate topics
    covered_by_units: set[str] = set()
    seen_topics: set[str] = set()
    for unit in curriculum.units:
        valid_refs = [oid for oid in unit.outcome_ids if oid in outcome_ids]
        if not valid_refs:
            issues.append(
                ConsistencyIssue(
                    section="units",
                    severity="error",
                    message=f"Unit {unit.id} ({unit.title}) does not map to any valid learning outcome.",
                )
            )
        covered_by_units.update(valid_refs)

        for topic in unit.topics:
            key = topic.title.strip().lower()
            if key in seen_topics:
                issues.append(
                    ConsistencyIssue(
                        section="units",
                        severity="warning",
                        message=f"Duplicate topic '{topic.title}' found in unit {unit.id}.",
                    )
                )
            seen_topics.add(key)

    # 5. Every outcome is covered by at least one unit and one assessment
    covered_by_assessments: set[str] = set()
    for assessment in curriculum.assessments:
        for oid in assessment.outcome_ids:
            if oid not in outcome_ids:
                issues.append(
                    ConsistencyIssue(
                        section="assessments",
                        severity="error",
                        message=f"Assessment {assessment.id} references unknown outcome '{oid}'.",
                    )
                )
            else:
                covered_by_assessments.add(oid)

    for oid in outcome_ids:
        if oid not in covered_by_units:
            issues.append(
                ConsistencyIssue(
                    section="outcomes",
                    severity="error",
                    message=f"Learning outcome {oid} is not covered by any unit.",
                )
            )
        if oid not in covered_by_assessments:
            issues.append(
                ConsistencyIssue(
                    section="assessments",
                    severity="error",
                    message=f"Learning outcome {oid} is not assessed by any assessment.",
                )
            )

    # 6. Exercises/projects, skills, resources reference valid unit IDs
    for item in curriculum.exercises_and_projects:
        bad_units = [uid for uid in item.unit_ids if uid not in unit_ids]
        if bad_units:
            issues.append(
                ConsistencyIssue(
                    section="exercises_and_projects",
                    severity="error",
                    message=f"{item.id} references unknown unit IDs: {bad_units}.",
                )
            )

    # 7. Assessment weights sum to ~100%
    total_weight = sum(a.weight for a in curriculum.assessments)
    if abs(total_weight - 100.0) > 1.0:
        issues.append(
            ConsistencyIssue(
                section="assessments",
                severity="warning",
                message=f"Assessment weights sum to {total_weight:.1f}%, expected 100%.",
            )
        )

    # 8. Locked/extracted unit titles and order check
    if expected_unit_titles:
        actual_titles = [u.title.strip().lower() for u in curriculum.units]
        expected_lower = [t.strip().lower() for t in expected_unit_titles]
        if actual_titles != expected_lower:
            issues.append(
                ConsistencyIssue(
                    section="units",
                    severity="error",
                    message=(
                        "Locked or extracted unit titles/order were altered. "
                        f"Expected {expected_unit_titles}, got {[u.title for u in curriculum.units]}."
                    ),
                )
            )

    has_errors = any(issue.severity == "error" for issue in issues)
    return ConsistencyReport(valid=not has_errors, issues=issues)
