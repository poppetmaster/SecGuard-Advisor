"""Interruption before and after persisting the report version link."""

from __future__ import annotations

from sqlalchemy import select
from tests.fixtures.notifications import (
    fake_charts,
    fake_pdf,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
)

from secguard_advisor.db.models import (
    NotificationEvent,
    NotificationRule,
    NotificationRuleEvaluation,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.executor import run_pending_evaluations
from secguard_advisor.notifications.rules import rule_content_policy, rule_filters
from secguard_advisor.reports.service import create_report_version


def _run(report_context, transport: StubTelegramTransport) -> list[str]:
    return run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        transport,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    )


def _evaluation(report_context) -> NotificationRuleEvaluation:
    with report_context.session_factory() as session:
        return session.scalar(select(NotificationRuleEvaluation))


def test_crash_before_link_recovers_the_same_version(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    evaluation = _evaluation(report_context)
    assert evaluation.report_version_id is None

    with report_context.session_factory() as session:
        rule = session.get(NotificationRule, evaluation.rule_id)
        result = create_report_version(
            session,
            report_context.settings,
            case_id=report_context.case_id,
            snapshot_id=evaluation.import_id,
            filters=rule_filters(rule),
            content_policy=rule_content_policy(rule),
            author="Regla automática",
            synthesize=False,
            generation_key=evaluation.generation_key,
            session_factory=report_context.session_factory,
            chart_renderer=fake_charts,
            pdf_renderer=fake_pdf,
        )
        session.commit()
        orphan_version_id = result.version_id

    transport = StubTelegramTransport()
    assert _run(report_context, transport) == ["done"]

    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        assert session.scalar(select(ReportVersion.id)) == orphan_version_id
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.report_version_id == orphan_version_id
        assert evaluation.status == "done"
        assert len(list(session.scalars(select(NotificationEvent)))) == 1


def test_crash_after_link_reuses_version_and_events(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    transport = StubTelegramTransport()
    assert _run(report_context, transport) == ["done"]
    calls = len(transport.calls)
    with report_context.session_factory() as session:
        version_id = session.scalar(select(ReportVersion.id))
        event_id = session.scalar(select(NotificationEvent.id))
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        evaluation.status = "pending"
        evaluation.claimed_at = None
        session.commit()

    assert _run(report_context, transport) == ["done"]

    assert len(transport.calls) == calls
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        assert session.scalar(select(ReportVersion.id)) == version_id
        assert session.scalar(select(NotificationEvent.id)) == event_id
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.report_version_id == version_id


def test_generation_key_is_stable_across_evaluations(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    evaluation = _evaluation(report_context)
    assert evaluation.generation_key == f"auto:{evaluation.id}"
    assert evaluation.generation_key.startswith("auto:")
