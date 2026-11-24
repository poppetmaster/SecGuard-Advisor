"""Versioned rules, activation and content fingerprint."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from tests.fixtures.notifications import make_eligible_contact, make_rule, stage_and_confirm

from secguard_advisor.db.models import NotificationRule, NotificationRuleEvaluation
from secguard_advisor.notifications.contacts import set_consent
from secguard_advisor.notifications.errors import NotificationError
from secguard_advisor.notifications.rules import (
    activate_rule,
    active_rule,
    create_rule,
    deactivate_rule,
    list_rules,
    normalize_filters,
    rule_content_policy,
    rule_filters,
    verify_rule_integrity,
)


def test_new_rule_is_draft_without_activation(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    with report_context.session_factory() as session:
        rule = create_rule(
            session,
            case_id=report_context.case_id,
            contact_ids=[contact.id],
            filters={"severity_level": "4"},
            content_policy={"detail_level": "executive"},
            synthesis_policy="factual_only",
            author="Responsable",
        )
        session.commit()
        assert rule.status == "draft"
        assert rule.activated_at is None
        assert rule.version == 1
        assert rule.trigger_type == "qualys_import_confirmed"
        assert rule_filters(rule).severity_level == 4


def test_activation_requires_eligible_recipients(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id])
    with report_context.session_factory() as session:
        set_consent(session, contact.id, "revoked", declared_by="Prueba")
        session.commit()
    with report_context.session_factory() as session, pytest.raises(NotificationError) as error:
        activate_rule(
            session, case_id=report_context.case_id, rule_id=rule_id, author="Responsable"
        )
    assert error.value.code == "consent_missing"
    with report_context.session_factory() as session:
        assert session.get(NotificationRule, rule_id).status == "draft"


def test_activation_requires_declared_author(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id], author="")
    with report_context.session_factory() as session, pytest.raises(NotificationError) as error:
        activate_rule(session, case_id=report_context.case_id, rule_id=rule_id, author="")
    assert error.value.code == "rule_author_required"


def test_content_change_creates_new_version_and_supersedes(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    first_id = make_rule(report_context, [contact.id], activate=True)
    second_id = make_rule(
        report_context,
        [contact.id],
        filters={"severity_level": "5", "status_group": "pending_known"},
    )
    with report_context.session_factory() as session:
        first = session.get(NotificationRule, first_id)
        second = session.get(NotificationRule, second_id)
        assert first.status == "superseded"
        assert second.status == "draft"
        assert second.version == 2
        assert second.supersedes_rule_id == first_id
        assert first.content_sha256 != second.content_sha256
        assert active_rule(session, report_context.case_id) is None
        assert next(iter(list_rules(session, report_context.case_id))).id == second_id


def test_deactivation_skips_pending_evaluations(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation is not None and evaluation.status == "pending"
    with report_context.session_factory() as session:
        deactivate_rule(session, case_id=report_context.case_id, rule_id=rule_id)
        session.commit()
    with report_context.session_factory() as session:
        rule = session.get(NotificationRule, rule_id)
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert rule.status == "disabled"
        assert rule.deactivated_at is not None
        assert evaluation.status == "skipped"
        assert evaluation.reason_code == "rule_disabled"


def test_content_policy_forces_safe_values(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(
        report_context,
        [contact.id],
        content_policy={
            "detail_level": "technical",
            "include_aliases": False,
            "allow_ip": True,
            "allow_internal_names": True,
            "include_results": True,
            "include_case_title": True,
        },
    )
    with report_context.session_factory() as session:
        policy = rule_content_policy(session.get(NotificationRule, rule_id))
    assert policy["detail_level"] == "technical"
    assert policy["include_aliases"] is False
    assert policy["allow_ip"] is False
    assert policy["allow_internal_names"] is False
    assert policy["include_results"] is False
    assert policy["include_case_title"] is False


def test_filters_reject_unsafe_values_and_ignore_priorities() -> None:
    normalized = normalize_filters({"severity_level": "3", "priority": "true", "P1": "x"})
    assert normalized["severity_level"] == 3
    assert normalized["priority"] is True
    assert "P1" not in normalized
    with pytest.raises(NotificationError):
        normalize_filters({"severity_level": "9"})
    with pytest.raises(NotificationError):
        normalize_filters({"status_group": "P1"})


def test_activation_rejects_modified_conditions(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id])
    with report_context.session_factory() as session:
        rule = session.get(NotificationRule, rule_id)
        rule.conditions_json = rule.conditions_json.replace(
            '"severity_level":null', '"severity_level":5'
        )
        session.commit()
        assert verify_rule_integrity(session, rule) == "rule_content_changed"
    with report_context.session_factory() as session, pytest.raises(NotificationError) as error:
        activate_rule(
            session, case_id=report_context.case_id, rule_id=rule_id, author="Responsable"
        )
    assert error.value.code == "rule_content_changed"
