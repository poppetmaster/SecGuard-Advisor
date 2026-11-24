"""Bounded recovery, operational processing and exclusive claims."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from tests.fixtures.notifications import (
    fake_charts,
    fake_pdf,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
)

from secguard_advisor.db.models import (
    NotificationComponent,
    NotificationEvent,
    NotificationRuleEvaluation,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.evaluations import (
    claim_evaluation,
    recover_stale_claims,
)
from secguard_advisor.notifications.executor import (
    execute_evaluation,
    run_pending_evaluations,
)


def _evaluation_id(report_context) -> str:
    with report_context.session_factory() as session:
        return session.scalar(select(NotificationRuleEvaluation.id))


def _make_stale(report_context, *, attempts: int = 0) -> None:
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        evaluation.status = "claimed"
        evaluation.claimed_at = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        evaluation.recovery_attempts = attempts
        session.commit()


def test_first_recovery_allowed_and_second_exhausted(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)

    _make_stale(report_context)
    first = recover_stale_claims(report_context.session_factory)
    assert (first.recovered, first.exhausted) == (1, 0)
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "pending"
        assert evaluation.recovery_attempts == 1
        assert evaluation.claimed_at is None

    _make_stale(report_context, attempts=1)
    second = recover_stale_claims(report_context.session_factory)
    assert (second.recovered, second.exhausted) == (0, 1)
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "failed"
        assert evaluation.error_code == "recovery_exhausted"
        assert evaluation.recovery_attempts == 1
        assert evaluation.finished_at is not None


def test_recovery_does_not_resend_accepted_or_uncertain_components(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    first_transport = StubTelegramTransport()
    first_transport.uncertain_on.add("send_document")
    assert run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        first_transport,
        case_id=report_context.case_id,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    ) == ["done"]
    assert len(first_transport.calls) == 2

    _make_stale(report_context)
    recovered = recover_stale_claims(report_context.session_factory)
    assert recovered.recovered == 1
    second_transport = StubTelegramTransport()
    assert run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        second_transport,
        case_id=report_context.case_id,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    ) == ["done"]

    assert second_transport.calls == []
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        components = {
            row.kind: row.status for row in session.scalars(select(NotificationComponent))
        }
        assert components["summary"] == "accepted"
        assert components["document"] == "uncertain"
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.reason_code == "delivery_uncertain"


def test_two_executors_generate_and_deliver_once(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    evaluation_id = _evaluation_id(report_context)
    transport = StubTelegramTransport()
    barrier = threading.Barrier(2)

    def _execute() -> str:
        barrier.wait()
        return execute_evaluation(
            report_context.session_factory,
            report_context.settings,
            transport,
            evaluation_id,
            chart_renderer=fake_charts,
            pdf_renderer=fake_pdf,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [future.result() for future in (pool.submit(_execute), pool.submit(_execute))]

    assert "done" in results
    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        assert session.query(NotificationEvent).count() == 1
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "done"
        assert evaluation.recovery_attempts == 0


def test_claimed_evaluation_cannot_be_claimed_again(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    evaluation_id = _evaluation_id(report_context)
    with report_context.session_factory() as session:
        assert claim_evaluation(session, evaluation_id) is True
        session.commit()
    with report_context.session_factory() as session:
        assert claim_evaluation(session, evaluation_id) is False
        status = session.scalar(select(NotificationRuleEvaluation.status))
        assert status == "claimed"


def test_claim_before_expiry_survives_and_recovers_after(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    evaluation_id = _evaluation_id(report_context)
    with report_context.session_factory() as session:
        assert claim_evaluation(session, evaluation_id) is True
        session.commit()

    # Startup before the claim expires: nothing changes.
    summary = recover_stale_claims(report_context.session_factory)
    assert (summary.recovered, summary.exhausted) == (0, 0)
    with report_context.session_factory() as session:
        assert session.scalar(select(NotificationRuleEvaluation.status)) == "claimed"

    # After the expiry, the operational processing recovers and completes it.
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        evaluation.claimed_at = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
        session.commit()
    summary = recover_stale_claims(report_context.session_factory)
    assert summary.recovered == 1
    transport = StubTelegramTransport()
    assert run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        transport,
        case_id=report_context.case_id,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    ) == ["done"]
    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "done"
        assert evaluation.recovery_attempts == 1
