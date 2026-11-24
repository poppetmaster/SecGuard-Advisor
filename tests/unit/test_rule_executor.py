"""Automatic executor: generation, filters and per-recipient events."""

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
from secguard_advisor.reports.canonical import parse_json


def _run(report_context, transport: StubTelegramTransport) -> list[str]:
    return run_pending_evaluations(
        report_context.session_factory,
        report_context.settings,
        transport,
        chart_renderer=fake_charts,
        pdf_renderer=fake_pdf,
    )


def test_automatic_execution_sends_to_every_rule_recipient(report_context) -> None:
    first, _ = make_eligible_contact(report_context, alias="Operaciones", chat_id="111111111")
    second, _ = make_eligible_contact(report_context, alias="Dirección", chat_id="222222222")
    rule_id = make_rule(
        report_context,
        [first.id, second.id],
        filters={"severity_level": "4", "status_group": "pending_known"},
        content_policy={"detail_level": "technical"},
        activate=True,
    )
    stage_and_confirm(report_context)
    transport = StubTelegramTransport()

    assert _run(report_context, transport) == ["done"]

    messages = [call for call in transport.calls if call.method == "send_message"]
    documents = [call for call in transport.calls if call.method == "send_document"]
    assert {call.chat_id for call in messages} == {"111111111", "222222222"}
    assert {call.chat_id for call in documents} == {"111111111", "222222222"}
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 1
        version = session.scalar(select(ReportVersion))
        dataset = parse_json(version.dataset_json)
        assert dataset["filters"]["severity_level"] == 4
        assert dataset["filters"]["status_group"] == "pending_known"
        assert dataset["content_policy"]["detail_level"] == "technical"
        assert dataset["content_policy"]["allow_ip"] is False
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "done"
        assert evaluation.report_version_id == version.id
        assert evaluation.reason_code is None
        events = list(session.scalars(select(NotificationEvent)))
        assert len(events) == 2
        assert {event.mode for event in events} == {"automatic"}
        assert {event.rule_id for event in events} == {rule_id}
        assert {event.rule_version for event in events} == {1}
        assert {event.status for event in events} == {"accepted"}


def test_disabled_rule_blocks_generation(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    rule_id = make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        session.get(NotificationRule, rule_id).status = "disabled"
        session.commit()
    transport = StubTelegramTransport()

    assert _run(report_context, transport) == ["skipped"]

    assert transport.calls == []
    with report_context.session_factory() as session:
        assert session.query(ReportVersion).count() == 0
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "skipped"
        assert evaluation.reason_code == "rule_inactive"


def test_rule_without_eligible_recipients_is_skipped_before_generation(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    stage_and_confirm(report_context)
    from secguard_advisor.notifications.contacts import set_consent

    with report_context.session_factory() as session:
        set_consent(session, contact.id, "revoked", declared_by="Prueba")
        session.commit()
    transport = StubTelegramTransport()

    assert _run(report_context, transport) == ["skipped"]

    with report_context.session_factory() as session:
        event = session.scalar(select(NotificationEvent))
        assert event.status == "skipped"
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation.status == "skipped"
        assert evaluation.reason_code == "consent_missing"
    assert transport.calls == []
