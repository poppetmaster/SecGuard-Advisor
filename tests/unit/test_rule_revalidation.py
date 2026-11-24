"""Automatic revalidation before each component: rule, recipient and manifest."""

from __future__ import annotations

import hashlib
from pathlib import Path

from sqlalchemy import select
from tests.fixtures.notifications import (
    create_ready_report,
    make_eligible_contact,
    make_rule,
)

from secguard_advisor.db.models import (
    NotificationComponent,
    NotificationEvent,
    NotificationRule,
    ReportArtifact,
    ReportVersion,
)
from secguard_advisor.notifications.channels.telegram import StubTelegramTransport
from secguard_advisor.notifications.contacts import set_consent
from secguard_advisor.notifications.delivery import ensure_event
from secguard_advisor.notifications.executor import execute_event
from secguard_advisor.notifications.manifest import build_manifest
from secguard_advisor.reports.canonical import parse_json


def _automatic_event(report_context, *, chat_id: str = "123456789"):
    report = create_ready_report(report_context)
    contact, _ = make_eligible_contact(report_context, chat_id=chat_id)
    rule_id = make_rule(report_context, [contact.id], activate=True)
    with report_context.session_factory() as session:
        version = session.get(ReportVersion, report.version_id)
        rule = session.get(NotificationRule, rule_id)
        manifest = build_manifest(session, version, [contact.id])
        event, _created = ensure_event(
            session,
            version=version,
            contact=contact,
            manifest=manifest,
            mode="automatic",
            rule_id=rule.id,
            rule_version=rule.version,
        )
        session.commit()
        return event.id, rule_id, contact.id, report.version_id


def _component_states(report_context, event_id: str) -> dict[str, tuple[str, str | None]]:
    with report_context.session_factory() as session:
        rows = session.scalars(
            select(NotificationComponent).where(NotificationComponent.event_id == event_id)
        )
        return {row.kind: (row.status, row.error_code) for row in rows}


def test_disabled_rule_blocks_before_any_call(report_context) -> None:
    event_id, rule_id, _contact_id, _version_id = _automatic_event(report_context)
    with report_context.session_factory() as session:
        session.get(NotificationRule, rule_id).status = "disabled"
        session.commit()
    transport = StubTelegramTransport()

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )

    assert status == "skipped"
    assert transport.calls == []
    assert _component_states(report_context, event_id) == {
        "summary": ("skipped", "rule_inactive"),
        "document": ("skipped", "rule_inactive"),
    }


def test_revoked_consent_blocks_before_any_call(report_context) -> None:
    event_id, _rule_id, contact_id, _version_id = _automatic_event(report_context)
    with report_context.session_factory() as session:
        set_consent(session, contact_id, "revoked", declared_by="Prueba")
        session.commit()
    transport = StubTelegramTransport()

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )

    assert status == "skipped"
    assert transport.calls == []
    states = _component_states(report_context, event_id)
    assert states["summary"] == ("skipped", "consent_missing")
    assert states["document"] == ("skipped", "consent_missing")


def test_removed_case_link_blocks(report_context) -> None:
    event_id, _rule_id, contact_id, _version_id = _automatic_event(report_context)
    from secguard_advisor.notifications.contacts import authorize_case

    with report_context.session_factory() as session:
        authorize_case(
            session,
            contact_id=contact_id,
            case_id=report_context.case_id,
            authorized=False,
        )
        session.commit()
    transport = StubTelegramTransport()

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )

    assert status == "skipped"
    assert transport.calls == []
    assert _component_states(report_context, event_id)["summary"] == (
        "skipped",
        "case_not_authorized",
    )


def test_tampered_event_manifest_blocks(report_context) -> None:
    event_id, _rule_id, _contact_id, _version_id = _automatic_event(report_context)
    with report_context.session_factory() as session:
        event = session.get(NotificationEvent, event_id)
        event.manifest_sha256 = "0" * 64
        session.commit()
    transport = StubTelegramTransport()

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )

    assert status == "skipped"
    assert transport.calls == []
    assert _component_states(report_context, event_id)["summary"] == (
        "skipped",
        "manifest_mismatch",
    )


class RevokingTransport(StubTelegramTransport):
    def __init__(self, factory, contact_id: str) -> None:
        super().__init__()
        self.factory = factory
        self.contact_id = contact_id

    def send_message(self, chat_id: str, text: str):
        result = super().send_message(chat_id, text)
        with self.factory() as session:
            set_consent(session, self.contact_id, "revoked", declared_by="Prueba")
            session.commit()
        return result


def test_revocation_between_components_keeps_accepted_summary(report_context) -> None:
    event_id, _rule_id, contact_id, _version_id = _automatic_event(report_context)
    transport = RevokingTransport(report_context.session_factory, contact_id)

    status = execute_event(
        report_context.session_factory, report_context.settings, transport, event_id
    )

    assert status == "partial"
    assert sum(1 for call in transport.calls if call.method == "send_message") == 1
    assert sum(1 for call in transport.calls if call.method == "send_document") == 0
    states = _component_states(report_context, event_id)
    assert states["summary"] == ("accepted", None)
    assert states["document"] == ("skipped", "consent_missing")


def test_tampered_pdf_blocks_automatic_before_summary(report_context) -> None:
    event_id, _rule_id, _contact_id, version_id = _automatic_event(report_context)
    with report_context.session_factory() as session:
        artifact = session.scalar(
            select(ReportArtifact).where(
                ReportArtifact.report_version_id == version_id,
                ReportArtifact.kind == "pdf",
            )
        )
        path = Path(report_context.settings.reports_dir) / artifact.relative_path
    original = path.read_bytes()
    path.write_bytes(original + b"tampered")
    try:
        transport = StubTelegramTransport()
        status = execute_event(
            report_context.session_factory, report_context.settings, transport, event_id
        )
        assert status == "failed"
        assert transport.calls == []
        states = _component_states(report_context, event_id)
        assert states["summary"] == ("failed", "pdf_integrity_mismatch")
        assert states["document"] == ("failed", "pdf_integrity_mismatch")
    finally:
        path.write_bytes(original)
    with report_context.session_factory() as session:
        event = session.get(NotificationEvent, event_id)
        stored = parse_json(event.manifest_json)
    assert hashlib.sha256(original).hexdigest() == stored["pdf_sha256"]
