"""Durable evaluation records and claims."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from tests.fixtures.notifications import (
    create_ready_report,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
)

from secguard_advisor.db.models import NotificationRuleEvaluation, QualysImport
from secguard_advisor.notifications.evaluations import (
    claim_evaluation,
    enqueue_confirmed_import,
    list_evaluations,
    mark_evaluation,
    recover_stale_claims,
)


def test_draft_rule_does_not_enqueue(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id])
    stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        assert session.scalar(select(NotificationRuleEvaluation)) is None


def test_active_rule_enqueues_on_confirmed_import(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id], activate=True)
    import_id = stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation is not None
        assert evaluation.rule_id == rule_id
        assert evaluation.import_id == import_id
        assert evaluation.status == "pending"
        assert evaluation.generation_key == f"auto:{evaluation.id}"
        assert evaluation.report_version_id is None


def test_enqueue_is_idempotent_per_rule_and_import(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    import_id = stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        record = session.get(QualysImport, import_id)
        assert enqueue_confirmed_import(session, record) == []
        session.commit()
    with report_context.session_factory() as session:
        assert len(list_evaluations(session, report_context.case_id)) == 1


def test_claim_is_atomic_and_stale_claims_return_to_pending(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        evaluation_id = session.scalar(select(NotificationRuleEvaluation.id))

    with report_context.session_factory() as first:
        assert claim_evaluation(first, evaluation_id) is True
        first.commit()
    with report_context.session_factory() as second:
        assert claim_evaluation(second, evaluation_id) is False
        second.commit()

    assert recover_stale_claims(report_context.session_factory).recovered == 0
    with report_context.session_factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        evaluation.claimed_at = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        session.commit()
    first = recover_stale_claims(report_context.session_factory)
    assert first.recovered == 1
    assert first.exhausted == 0
    with report_context.session_factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        assert evaluation.status == "pending"
        assert evaluation.claimed_at is None
        assert evaluation.recovery_attempts == 1


def test_mark_sets_finish_and_preserves_version(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    report = create_ready_report(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        evaluation_id = session.scalar(select(NotificationRuleEvaluation.id))
    with report_context.session_factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        mark_evaluation(session, evaluation, status="done", report_version_id=report.version_id)
        session.commit()
    with report_context.session_factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        assert evaluation.status == "done"
        assert evaluation.report_version_id == report.version_id
        assert evaluation.finished_at is not None
        mark_evaluation(session, evaluation, status="failed", error_code="generation_failed")
        session.commit()
    with report_context.session_factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        assert evaluation.report_version_id == report.version_id
        assert evaluation.error_code == "generation_failed"
