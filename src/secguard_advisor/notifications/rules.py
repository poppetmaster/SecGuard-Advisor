"""Versioned per-case rules for automatic report delivery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from secguard_advisor.db.models import (
    Case,
    ContactChannel,
    NotificationRule,
    NotificationRuleContact,
    NotificationRuleEvaluation,
    utc_now_iso,
)
from secguard_advisor.notifications.contacts import eligibility_error, is_eligible
from secguard_advisor.notifications.errors import NotificationError
from secguard_advisor.reports.canonical import canonical_json, canonical_sha256, parse_json
from secguard_advisor.reports.metrics import ReportFilters
from secguard_advisor.reports.privacy import DEFAULT_CONTENT_POLICY, normalize_content_policy

SYNTHESIS_POLICIES = ("factual_only", "ai_if_budget")
TRIGGER_TYPE = "qualys_import_confirmed"
# Outbound content never enables these, regardless of the submitted form.
FORCED_SAFE_POLICY: dict[str, Any] = {
    "allow_ip": False,
    "allow_internal_names": False,
    "include_results": False,
    "include_case_title": False,
}
FILTER_ENUMS = {
    "exploitability": ("positive", "negative_no_info", "indeterminate"),
    "malware": ("positive", "negative_no_info", "indeterminate"),
    "status_group": ("pending_known", "fixed", "manual_review"),
}


@dataclass(frozen=True, slots=True)
class RuleView:
    rule: NotificationRule
    contacts: tuple[ContactChannel, ...]
    conditions: dict[str, Any]
    content_policy: dict[str, Any]
    evaluations: tuple[NotificationRuleEvaluation, ...]


def _case(session: Session, case_id: str) -> Case:
    case = session.get(Case, case_id)
    if case is None:
        raise NotificationError("case_not_found", "El caso no existe.")
    return case


def _clean_text(value: Any, limit: int = 120) -> str | None:
    text = str(value or "").strip()
    return text[:limit] or None


def normalize_filters(values: dict[str, Any] | None) -> dict[str, Any]:
    """Validate the rule's report filters; never accept priorities P1-P4."""
    raw = values or {}
    asset = _clean_text(raw.get("asset"), 200)
    qid = _clean_text(raw.get("qid"), 40)
    cve = _clean_text(raw.get("cve"), 40)
    severity = raw.get("severity_level")
    if severity in ("", None):
        severity_level = None
    else:
        try:
            severity_level = int(severity)
        except (TypeError, ValueError) as exc:
            raise NotificationError("invalid_filters", "La severidad no es válida.") from exc
        if severity_level not in (1, 2, 3, 4, 5):
            raise NotificationError("invalid_filters", "La severidad debe estar entre 1 y 5.")
    normalized: dict[str, Any] = {}
    for key, allowed in FILTER_ENUMS.items():
        value = raw.get(key)
        if value in ("", None):
            normalized[key] = None
        elif value in allowed:
            normalized[key] = value
        else:
            raise NotificationError("invalid_filters", f"El filtro {key} no es válido.")
    priority = raw.get("priority")
    if priority in ("", None):
        priority_value = None
    elif str(priority).lower() in {"true", "on", "1"}:
        priority_value = True
    elif str(priority).lower() in {"false", "0"}:
        priority_value = False
    else:
        raise NotificationError("invalid_filters", "La prioridad conjunta no es válida.")
    return {
        "asset": asset,
        "qid": qid,
        "cve": cve,
        "severity_level": severity_level,
        "exploitability": normalized["exploitability"],
        "malware": normalized["malware"],
        "priority": priority_value,
        "status_group": normalized["status_group"],
    }


def normalize_rule_policy(values: dict[str, Any] | None) -> dict[str, Any]:
    """Return a policy that can never enable unsafe outbound content."""
    policy = normalize_content_policy(values)
    policy.update(FORCED_SAFE_POLICY)
    return policy


def conditions_payload(filters: dict[str, Any]) -> dict[str, Any]:
    return {"filters": dict(filters)}


def rule_filters(rule: NotificationRule) -> ReportFilters:
    payload = parse_json(rule.conditions_json)
    filters = payload.get("filters") or {}
    return ReportFilters(
        asset=filters.get("asset"),
        qid=filters.get("qid"),
        cve=filters.get("cve"),
        severity_level=filters.get("severity_level"),
        exploitability=filters.get("exploitability"),
        malware=filters.get("malware"),
        priority=filters.get("priority"),
        status_group=filters.get("status_group"),
    )


def rule_content_policy(rule: NotificationRule) -> dict[str, Any]:
    return normalize_rule_policy(parse_json(rule.content_policy_json))


def rule_contact_ids(session: Session, rule_id: str) -> list[str]:
    return list(
        session.scalars(
            select(NotificationRuleContact.contact_id)
            .where(NotificationRuleContact.rule_id == rule_id)
            .order_by(NotificationRuleContact.contact_id)
        )
    )


def rule_contacts(session: Session, rule_id: str) -> list[ContactChannel]:
    ids = rule_contact_ids(session, rule_id)
    if not ids:
        return []
    rows = session.scalars(select(ContactChannel).where(ContactChannel.id.in_(ids)))
    by_id = {row.id: row for row in rows}
    return [by_id[contact_id] for contact_id in ids if contact_id in by_id]


def content_fingerprint(
    *,
    conditions: dict[str, Any],
    content_policy: dict[str, Any],
    synthesis_policy: str,
    contact_ids: list[str],
) -> str:
    return canonical_sha256(
        {
            "trigger": TRIGGER_TYPE,
            "conditions": conditions,
            "content_policy": content_policy,
            "synthesis_policy": synthesis_policy,
            "contacts": sorted(dict.fromkeys(contact_ids)),
        }
    )


def _set_contacts(session: Session, rule: NotificationRule, contact_ids: list[str]) -> None:
    for contact_id in dict.fromkeys(contact_ids):
        session.add(NotificationRuleContact(rule_id=rule.id, contact_id=contact_id))


def create_rule(
    session: Session,
    *,
    case_id: str,
    contact_ids: list[str],
    filters: dict[str, Any] | None,
    content_policy: dict[str, Any] | None,
    synthesis_policy: str,
    author: str,
) -> NotificationRule:
    """Create a new draft version; it never activates itself."""
    _case(session, case_id)
    recipients = [contact_id for contact_id in dict.fromkeys(contact_ids) if contact_id]
    if not recipients:
        raise NotificationError("rule_recipient_required", "Elegí al menos un destinatario.")
    for contact_id in recipients:
        contact = session.get(ContactChannel, contact_id)
        if contact is None:
            raise NotificationError("contact_not_found", "El contacto no existe.")
        if eligibility_error(session, contact=contact, case_id=case_id) is not None:
            raise NotificationError(
                "contact_not_eligible",
                "Un destinatario no está verificado, consentido, activo o vinculado al caso.",
            )
    if synthesis_policy not in SYNTHESIS_POLICIES:
        raise NotificationError("invalid_synthesis_policy", "La política de síntesis no es válida.")
    conditions = conditions_payload(normalize_filters(filters))
    policy = normalize_rule_policy(content_policy)
    fingerprint = content_fingerprint(
        conditions=conditions,
        content_policy=policy,
        synthesis_policy=synthesis_policy,
        contact_ids=recipients,
    )
    previous = list(
        session.scalars(
            select(NotificationRule)
            .where(
                NotificationRule.case_id == case_id,
                NotificationRule.status.in_(("draft", "active")),
            )
            .order_by(NotificationRule.version.desc())
        )
    )
    latest = session.scalar(
        select(func.max(NotificationRule.version)).where(NotificationRule.case_id == case_id)
    )
    version = int(latest or 0) + 1
    now = utc_now_iso()
    for rule in previous:
        rule.status = "superseded"
        rule.deactivated_at = now
    rule = NotificationRule(
        case_id=case_id,
        version=version,
        status="draft",
        trigger_type=TRIGGER_TYPE,
        conditions_json=canonical_json(conditions),
        content_policy_json=canonical_json(policy),
        synthesis_policy=synthesis_policy,
        author_declared=(author or "").strip()[:120],
        content_sha256=fingerprint,
        supersedes_rule_id=previous[0].id if previous else None,
    )
    session.add(rule)
    session.flush()
    _set_contacts(session, rule, recipients)
    session.flush()
    return rule


def get_rule(session: Session, case_id: str, rule_id: str) -> NotificationRule:
    rule = session.scalar(
        select(NotificationRule).where(
            NotificationRule.id == rule_id,
            NotificationRule.case_id == case_id,
        )
    )
    if rule is None:
        raise NotificationError("rule_not_found", "La regla no existe en este caso.")
    return rule


def list_rules(session: Session, case_id: str) -> list[NotificationRule]:
    return list(
        session.scalars(
            select(NotificationRule)
            .where(NotificationRule.case_id == case_id)
            .order_by(NotificationRule.version.desc())
        )
    )


def active_rule(session: Session, case_id: str) -> NotificationRule | None:
    return session.scalar(
        select(NotificationRule).where(
            NotificationRule.case_id == case_id,
            NotificationRule.status == "active",
        )
    )


def verify_rule_integrity(session: Session, rule: NotificationRule) -> str | None:
    """Return a safe reason when the stored rule content no longer matches its hash."""
    conditions = parse_json(rule.conditions_json)
    policy = normalize_rule_policy(parse_json(rule.content_policy_json))
    expected = content_fingerprint(
        conditions=conditions,
        content_policy=policy,
        synthesis_policy=rule.synthesis_policy,
        contact_ids=rule_contact_ids(session, rule.id),
    )
    return None if expected == rule.content_sha256 else "rule_content_changed"


def activate_rule(session: Session, *, case_id: str, rule_id: str, author: str) -> NotificationRule:
    rule = get_rule(session, case_id, rule_id)
    if rule.status not in {"draft", "disabled"}:
        raise NotificationError(
            "rule_not_activatable", "Solo una regla en borrador o desactivada puede activarse."
        )
    declared = (author or rule.author_declared or "").strip()[:120]
    if not declared:
        raise NotificationError("rule_author_required", "Declará quién activa la regla.")
    contacts = rule_contacts(session, rule.id)
    if not contacts:
        raise NotificationError("rule_recipient_required", "La regla no tiene destinatarios.")
    for contact in contacts:
        reason = eligibility_error(session, contact=contact, case_id=case_id)
        if reason is not None:
            raise NotificationError(
                reason,
                "Un destinatario dejó de estar verificado, consentido, activo o vinculado.",
            )
    if verify_rule_integrity(session, rule) is not None:
        raise NotificationError(
            "rule_content_changed", "Las condiciones cambiaron; creá una versión nueva."
        )
    now = utc_now_iso()
    for other in session.scalars(
        select(NotificationRule).where(
            NotificationRule.case_id == case_id,
            NotificationRule.status == "active",
            NotificationRule.id != rule.id,
        )
    ):
        other.status = "superseded"
        other.deactivated_at = now
    rule.status = "active"
    rule.author_declared = declared
    rule.activated_at = now
    rule.deactivated_at = None
    session.flush()
    return rule


def deactivate_rule(session: Session, *, case_id: str, rule_id: str) -> NotificationRule:
    rule = get_rule(session, case_id, rule_id)
    if rule.status != "active":
        raise NotificationError("rule_not_activatable", "La regla no está activa.")
    rule.status = "disabled"
    rule.deactivated_at = utc_now_iso()
    for evaluation in session.scalars(
        select(NotificationRuleEvaluation).where(
            NotificationRuleEvaluation.rule_id == rule.id,
            NotificationRuleEvaluation.status.in_(("pending", "claimed")),
        )
    ):
        evaluation.status = "skipped"
        evaluation.reason_code = "rule_disabled"
        evaluation.finished_at = rule.deactivated_at
    session.flush()
    return rule


def rule_view(
    session: Session,
    rule: NotificationRule,
    *,
    evaluations: tuple[NotificationRuleEvaluation, ...] = (),
) -> RuleView:
    return RuleView(
        rule=rule,
        contacts=tuple(rule_contacts(session, rule.id)),
        conditions=parse_json(rule.conditions_json),
        content_policy=rule_content_policy(rule),
        evaluations=evaluations,
    )


def rule_is_eligible(session: Session, rule: NotificationRule) -> bool:
    if rule.status != "active":
        return False
    return all(
        is_eligible(session, contact=contact, case_id=rule.case_id)
        for contact in rule_contacts(session, rule.id)
    )


def default_policy() -> dict[str, Any]:
    return normalize_rule_policy(DEFAULT_CONTENT_POLICY)
