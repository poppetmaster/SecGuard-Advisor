"""Manual and automatic delivery share one event per version and recipient."""

from __future__ import annotations

from tests.fixtures.notifications import (
    create_ready_report,
    make_confirmation,
    make_eligible_contact,
    make_rule,
)

from secguard_advisor.db.models import NotificationEvent, NotificationRule, ReportVersion
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.delivery import ensure_event, idempotency_key
from secguard_advisor.notifications.executor import execute_event
from secguard_advisor.notifications.manifest import build_manifest
from secguard_advisor.notifications.manual import send_manual
from secguard_advisor.reports.canonical import parse_json


def test_same_version_and_recipient_share_one_event(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    report = create_ready_report(report_context)
    rule_id = make_rule(report_context, [contact.id], activate=True)
    confirmation = make_confirmation(report_context, report, [contact.id])
    with report_context.session_factory() as session:
        version = session.get(ReportVersion, report.version_id)
        rule = session.get(NotificationRule, rule_id)
        manifest = build_manifest(session, version, [contact.id])
        automatic, created = ensure_event(
            session,
            version=version,
            contact=contact,
            manifest=manifest,
            mode="automatic",
            rule_id=rule.id,
            rule_version=rule.version,
        )
        session.commit()
        automatic_id = automatic.id
        assert created is True
        manual, created_again = ensure_event(
            session,
            version=version,
            contact=contact,
            manifest=parse_json(confirmation.manifest_json),
            mode="manual",
            confirmation_id=confirmation.id,
        )
        session.commit()
        assert created_again is False
        assert manual.id == automatic_id
        assert manual.idempotency_key == idempotency_key(
            report_context.case_id, report.version_id, contact.id
        )

    transport = StubTelegramTransport()
    status = execute_event(
        report_context.session_factory, report_context.settings, transport, automatic_id
    )
    assert status == "accepted"
    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 1
    with report_context.session_factory() as session:
        assert session.query(NotificationEvent).count() == 1


def test_manual_delivery_is_reused_by_automatic_rule(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    report = create_ready_report(report_context)
    confirmation = make_confirmation(report_context, report, [contact.id])
    transport = StubTelegramTransport()
    send_manual(
        report_context.session_factory,
        report_context.settings,
        transport,
        case_id=report_context.case_id,
        confirmation_id=confirmation.id,
    )
    manual_calls = len(transport.calls)
    assert manual_calls == 2
    rule_id = make_rule(report_context, [contact.id], activate=True)

    with report_context.session_factory() as session:
        version = session.get(ReportVersion, report.version_id)
        rule = session.get(NotificationRule, rule_id)
        manifest = build_manifest(session, version, [contact.id])
        event, created = ensure_event(
            session,
            version=version,
            contact=contact,
            manifest=manifest,
            mode="automatic",
            rule_id=rule.id,
            rule_version=rule.version,
        )
        session.commit()
        event_id = event.id
        assert created is False

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )
    assert status == "accepted"
    assert len(transport.calls) == manual_calls
    with report_context.session_factory() as session:
        event = session.get(NotificationEvent, event_id)
        assert event.mode == "manual"
        assert session.query(NotificationEvent).count() == 1
