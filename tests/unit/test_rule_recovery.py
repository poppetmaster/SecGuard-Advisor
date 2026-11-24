"""Restart, uncertain results and no automatic resend for automatic rules."""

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
    NotificationAttempt,
    NotificationComponent,
    NotificationEvent,
    NotificationRuleEvaluation,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.executor import (
    recover_interrupted,
    run_pending_evaluations,
)


def _run(report_context, transport: StubTelegramTransport) -> list[str]:
    return run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        transport,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    )


def _requeue(report_context) -> None:
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        evaluation.status = "pending"
        evaluation.claimed_at = None
        session.commit()


def test_restart_reuses_version_and_events_without_resending(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    transport = StubTelegramTransport()
    assert _run(report_context, transport) == ["done"]
    calls = len(transport.calls)
    with report_context.session_factory() as session:
        version_id = session.scalar(select(ReportVersion.id))
        event_ids = list(session.scalars(select(NotificationEvent.id)))
    _requeue(report_context)

    assert _run(report_context, transport) == ["done"]

    assert len(transport.calls) == calls
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        assert session.scalar(select(ReportVersion.id)) == version_id
        assert list(session.scalars(select(NotificationEvent.id))) == event_ids
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "done"
        assert evaluation.report_version_id == version_id


def test_uncertain_document_is_not_resent_after_restart(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    transport = StubTelegramTransport()
    transport.uncertain_on.add("send_document")

    assert _run(report_context, transport) == ["done"]

    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
    with report_context.session_factory() as session:
        event = session.scalar(select(NotificationEvent))
        assert event.status == "partial"
        components = {
            row.kind: row.status for row in session.scalars(select(NotificationComponent))
        }
        assert components["summary"] == "accepted"
        assert components["document"] == "uncertain"
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.reason_code == "delivery_uncertain"

    _requeue(report_context)
    assert _run(report_context, transport) == ["done"]
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
    with report_context.session_factory() as session:
        components = {
            row.kind: row.status for row in session.scalars(select(NotificationComponent))
        }
        assert components["document"] == "uncertain"


def test_restart_marks_in_flight_component_as_uncertain(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    _run(report_context, StubTelegramTransport())
    with report_context.session_factory() as session:
        version_id = session.scalar(select(ReportVersion.id))
        event = session.scalar(select(NotificationEvent))
        component = session.scalar(
            select(NotificationComponent).where(NotificationComponent.kind == "document")
        )
        component.status = "requested"
        session.add(
            NotificationAttempt(
                event_id=event.id,
                component_kind="document",
                attempt_no=component.attempt_count + 1,
                status="requested",
            )
        )
        session.commit()

    changed = recover_interrupted(report_context.session_factory)

    assert changed == 1
    with report_context.session_factory() as session:
        component = session.scalar(
            select(NotificationComponent).where(NotificationComponent.kind == "document")
        )
        assert component.status == "uncertain"
        assert component.error_code == "interrupted"
        assert session.query(ReportVersion).count() == 1
        assert session.scalar(select(ReportVersion.id)) == version_id
