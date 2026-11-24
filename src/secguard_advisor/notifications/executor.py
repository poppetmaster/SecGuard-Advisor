"""Short-transaction manual delivery executor."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from secguard_advisor.config import Settings
from secguard_advisor.db.models import (
    ContactChannel,
    NotificationAttempt,
    NotificationComponent,
    NotificationEvent,
    NotificationRule,
    NotificationRuleEvaluation,
    QualysImport,
    ReportArtifact,
    ReportConfirmation,
    ReportVersion,
    utc_now_iso,
)
from secguard_advisor.notifications.channels.base import TelegramError, TelegramTransport
from secguard_advisor.notifications.contacts import eligibility_error
from secguard_advisor.notifications.delivery import (
    claim_component,
    components,
    ensure_event,
    finish_attempt,
    refresh_event_status,
)
from secguard_advisor.notifications.errors import NotificationError
from secguard_advisor.notifications.evaluations import claim_evaluation, mark_evaluation
from secguard_advisor.notifications.manifest import build_manifest, build_recipient_manifest
from secguard_advisor.notifications.rules import (
    rule_contact_ids,
    rule_content_policy,
    rule_filters,
    verify_rule_integrity,
)
from secguard_advisor.reports.canonical import parse_json
from secguard_advisor.reports.errors import ReportError
from secguard_advisor.reports.metrics import matching_records
from secguard_advisor.reports.service import create_report_version

SENDABLE = ("prepared",)
BLOCKABLE = ("prepared", "failed")
RESOLVED = ("accepted", "uncertain", "requested")


class _Revalidation:
    __slots__ = ("contact", "error_code", "version")

    def __init__(
        self,
        contact: ContactChannel | None = None,
        version: ReportVersion | None = None,
        error_code: str | None = None,
    ) -> None:
        self.contact = contact
        self.version = version
        self.error_code = error_code

    @property
    def ok(self) -> bool:
        return self.error_code is None and self.contact is not None and self.version is not None


def _revalidate(session: Session, event: NotificationEvent) -> _Revalidation:
    """Revalidate the confirmed set, the recipient and this event's own scope."""
    contact = session.get(ContactChannel, event.contact_id)
    version = session.get(ReportVersion, event.report_version_id)
    if contact is None or version is None or version.status != "ready":
        return _Revalidation(error_code="component_revalidation_failed")
    stored = parse_json(event.manifest_json)
    approved_recipients_sha256 = stored.get("approved_recipients_sha256")
    if event.mode == "manual":
        if not event.confirmation_id:
            return _Revalidation(error_code="manifest_mismatch")
        confirmation = session.get(ReportConfirmation, event.confirmation_id)
        if confirmation is None or confirmation.invalidated_at is not None:
            return _Revalidation(error_code="manifest_mismatch")
        approved_ids = list(parse_json(confirmation.contacts_json))
        if contact.id not in approved_ids:
            return _Revalidation(error_code="manifest_mismatch")
        current = build_manifest(session, version, approved_ids)
        if current["manifest_sha256"] != confirmation.manifest_sha256:
            confirmation.invalidated_at = utc_now_iso()
            session.flush()
            return _Revalidation(error_code="manifest_mismatch")
        if approved_recipients_sha256 != current["recipients_sha256"]:
            return _Revalidation(error_code="manifest_mismatch")
    elif event.mode == "automatic":
        rule = session.get(NotificationRule, event.rule_id) if event.rule_id else None
        if (
            rule is None
            or rule.case_id != event.case_id
            or rule.status != "active"
            or event.rule_version != rule.version
            or verify_rule_integrity(session, rule) is not None
        ):
            return _Revalidation(error_code="rule_inactive")
        approved_ids = rule_contact_ids(session, rule.id)
        if contact.id not in approved_ids:
            return _Revalidation(error_code="rule_inactive")
        current = build_manifest(session, version, approved_ids)
        if approved_recipients_sha256 != current["recipients_sha256"]:
            return _Revalidation(error_code="manifest_mismatch")
    else:
        return _Revalidation(error_code="manifest_mismatch")
    reason = eligibility_error(session, contact=contact, case_id=event.case_id)
    if reason is not None:
        return _Revalidation(error_code=reason)
    if approved_recipients_sha256 is None:
        return _Revalidation(error_code="manifest_mismatch")
    expected = build_recipient_manifest(
        session,
        version,
        contact.id,
        approved_recipients_sha256=approved_recipients_sha256,
    )
    if expected["manifest_sha256"] != event.manifest_sha256:
        return _Revalidation(error_code="manifest_mismatch")
    return _Revalidation(contact=contact, version=version)


def _artifact_path(session: Session, version: ReportVersion) -> Path | None:
    artifact = session.scalar(
        select(ReportArtifact).where(
            ReportArtifact.report_version_id == version.id,
            ReportArtifact.kind == "pdf",
        )
    )
    return Path(artifact.relative_path) if artifact is not None else None


def load_validated_pdf(
    settings: Settings, session: Session, version: ReportVersion, expected_sha256: str
) -> tuple[bytes | None, str | None]:
    """Read the PDF once and verify the exact bytes against the approved hash."""
    relative = _artifact_path(session, version)
    if relative is None:
        return None, "document_render_failed"
    path = settings.reports_dir / relative
    if not path.is_file():
        return None, "document_render_failed"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        return None, "pdf_integrity_mismatch"
    return data, None


def _block_pending(session: Session, event: NotificationEvent, *, error_code: str) -> None:
    for component in components(session, event.id).values():
        if component.status in BLOCKABLE:
            component.status = "failed"
            component.error_code = error_code
            component.updated_at = utc_now_iso()
    refresh_event_status(session, event)


def _skip_remaining(session: Session, event: NotificationEvent, *, error_code: str) -> None:
    for component in components(session, event.id).values():
        if component.status in BLOCKABLE:
            component.status = "skipped"
            component.error_code = error_code
            component.updated_at = utc_now_iso()
    refresh_event_status(session, event)


def _finish(
    session: Session,
    *,
    event: NotificationEvent,
    kind: str,
    attempt_id: str,
    status: str,
    provider_message_id: str | None = None,
    error_code: str | None = None,
    duration_ms: int | None = None,
) -> bool:
    """Resolve a claimed component exactly once; stale results never overwrite newer state."""
    component = components(session, event.id)[kind]
    if component.status != "requested":
        return False
    attempt = session.get(NotificationAttempt, attempt_id)
    if attempt is None:
        return False
    finish_attempt(
        session,
        attempt,
        status=status,
        http_status=None,
        error_code=error_code,
        provider_message_id=provider_message_id,
        duration_ms=duration_ms,
        evidence_note=None,
    )
    component.status = status
    component.provider_message_id = provider_message_id or component.provider_message_id
    component.error_code = error_code
    component.updated_at = utc_now_iso()
    refresh_event_status(session, event)
    return True


def _status_snapshot(factory: sessionmaker[Session], event_id: str) -> tuple[str, dict[str, str]]:
    with factory() as session:
        event = session.get(NotificationEvent, event_id)
        assert event is not None
        return event.status, {
            kind: row.status for kind, row in components(session, event.id).items()
        }


def execute_event(
    factory: sessionmaker[Session],
    settings: Settings,
    transport: TelegramTransport,
    event_id: str,
) -> str:
    """Execute summary then PDF with short transactions and per-component claims."""
    with factory() as session:
        event = session.get(NotificationEvent, event_id)
        if event is None:
            raise NotificationError("event_not_found", "El evento no existe.")
        if event.status in {"accepted", "skipped"}:
            return event.status
        manifest = parse_json(event.manifest_json)
        version = session.get(ReportVersion, event.report_version_id)
        assert version is not None
        statuses = {kind: row.status for kind, row in components(session, event.id).items()}
        event.status = "sending"
        session.commit()

    if statuses.get("document") in SENDABLE:
        with factory() as read_session:
            pdf_bytes, pdf_error = load_validated_pdf(
                settings, read_session, version, manifest["pdf_sha256"]
            )
        if pdf_error is not None:
            with factory() as session:
                event = session.get(NotificationEvent, event_id)
                assert event is not None
                _block_pending(session, event, error_code=pdf_error)
                session.commit()
                return event.status
    else:
        pdf_bytes = None

    for kind in ("summary", "document"):
        with factory() as session:
            event = session.get(NotificationEvent, event_id)
            assert event is not None
            if components(session, event.id)[kind].status == "accepted":
                continue
            checked = _revalidate(session, event)
            if not checked.ok:
                _skip_remaining(
                    session, event, error_code=checked.error_code or "manifest_mismatch"
                )
                session.commit()
                return event.status
            attempt = claim_component(session, event=event, kind=kind)
            if attempt is None:
                session.commit()
                status, current = _status_snapshot(factory, event_id)
                if current.get(kind) == "accepted":
                    continue
                return status
            attempt_id = attempt.id
            chat_id = checked.contact.chat_id
            filename = f"informe-v{checked.version.version_number}.pdf"
            caption = f"Informe ejecutivo v{checked.version.version_number}"
            session.commit()

        started = time.perf_counter()
        try:
            if kind == "summary":
                result = transport.send_message(chat_id, manifest["outbound_text"])
            else:
                if pdf_bytes is None:
                    raise TelegramError("document_render_failed", "PDF no disponible.")
                if hashlib.sha256(pdf_bytes).hexdigest() != manifest["pdf_sha256"]:
                    raise TelegramError("pdf_integrity_mismatch", "El PDF no coincide.")
                result = transport.send_document(chat_id, filename, pdf_bytes, caption)
        except TelegramError as exc:
            status = "uncertain" if exc.uncertain else "failed"
            with factory() as session:
                event = session.get(NotificationEvent, event_id)
                assert event is not None
                _finish(
                    session,
                    event=event,
                    kind=kind,
                    attempt_id=attempt_id,
                    status=status,
                    error_code=exc.code,
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )
                if kind == "summary" and status == "failed":
                    _skip_remaining(session, event, error_code="summary_failed")
                session.commit()
                return event.status
        with factory() as session:
            event = session.get(NotificationEvent, event_id)
            assert event is not None
            _finish(
                session,
                event=event,
                kind=kind,
                attempt_id=attempt_id,
                status="accepted",
                provider_message_id=result.message_id,
                duration_ms=int((time.perf_counter() - started) * 1000),
            )
            session.commit()

    with factory() as session:
        event = session.get(NotificationEvent, event_id)
        assert event is not None
        return event.status


def _evaluation_status(factory: sessionmaker[Session], evaluation_id: str) -> str:
    with factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        return evaluation.status if evaluation is not None else "missing"


def _finish_evaluation(
    factory: sessionmaker[Session],
    evaluation_id: str,
    *,
    status: str,
    reason_code: str | None = None,
    error_code: str | None = None,
) -> None:
    with factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        if evaluation is None:
            return
        mark_evaluation(
            session,
            evaluation,
            status=status,
            reason_code=reason_code,
            error_code=error_code,
        )
        session.commit()


def execute_evaluation(
    factory: sessionmaker[Session],
    settings: Settings,
    transport: TelegramTransport,
    evaluation_id: str,
    *,
    generation_slot: Any | None = None,
    chart_renderer: Any | None = None,
    pdf_renderer: Any | None = None,
    synthesis_generator: Any | None = None,
) -> str:
    """Generate or recover one automatic report and deliver it, idempotently."""
    with factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        if evaluation is None:
            raise NotificationError("evaluation_not_found", "La evaluación no existe.")
        if evaluation.status != "pending":
            # Another execution owns the claim; only stale recovery returns it to pending.
            return evaluation.status
        claimed = claim_evaluation(session, evaluation_id)
        session.commit()
        if not claimed:
            return _evaluation_status(factory, evaluation_id)
        rule = session.get(NotificationRule, evaluation.rule_id)
        import_record = session.get(QualysImport, evaluation.import_id)
        case_id = evaluation.case_id
        if rule is None or rule.case_id != case_id or rule.status != "active":
            mark_evaluation(session, evaluation, status="skipped", reason_code="rule_inactive")
            session.commit()
            return evaluation.status
        if verify_rule_integrity(session, rule) is not None:
            mark_evaluation(
                session, evaluation, status="skipped", reason_code="rule_content_changed"
            )
            session.commit()
            return evaluation.status
        if import_record is None or import_record.status != "confirmed":
            mark_evaluation(
                session, evaluation, status="skipped", reason_code="import_not_confirmed"
            )
            session.commit()
            return evaluation.status
        snapshot_id = import_record.id
        filters = rule_filters(rule)
        if matching_records(session, case_id=case_id, snapshot=import_record, filters=filters) == 0:
            mark_evaluation(
                session, evaluation, status="skipped", reason_code="no_matching_records"
            )
            session.commit()
            return evaluation.status
        content_policy = rule_content_policy(rule)
        synthesize = rule.synthesis_policy == "ai_if_budget"
        author = f"Regla automática v{rule.version} · {rule.author_declared}".strip()
        generation_key = evaluation.generation_key
        rule_id = rule.id
        rule_version = rule.version
        contact_ids = rule_contact_ids(session, rule.id)
        session.commit()

    try:
        renderers: dict[str, Any] = {}
        if chart_renderer is not None:
            renderers["chart_renderer"] = chart_renderer
        if pdf_renderer is not None:
            renderers["pdf_renderer"] = pdf_renderer
        if synthesis_generator is not None:
            renderers["synthesis_generator"] = synthesis_generator
        with factory() as session:
            result = create_report_version(
                session,
                settings,
                case_id=case_id,
                snapshot_id=snapshot_id,
                filters=filters,
                content_policy=content_policy,
                author=author,
                synthesize=synthesize,
                generation_key=generation_key,
                session_factory=factory,
                generation_slot=generation_slot,
                **renderers,
            )
            session.commit()
    except ReportError as exc:
        _finish_evaluation(factory, evaluation_id, status="failed", error_code=exc.code)
        return "failed"

    with factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        assert evaluation is not None
        version = session.get(ReportVersion, result.version_id)
        if version is None or version.status != "ready":
            mark_evaluation(session, evaluation, status="failed", error_code="generation_failed")
            session.commit()
            return evaluation.status
        contacts = [
            contact
            for contact in (session.get(ContactChannel, cid) for cid in contact_ids)
            if contact is not None
        ]
        if not contacts:
            mark_evaluation(session, evaluation, status="skipped", reason_code="contact_unverified")
            session.commit()
            return evaluation.status
        manifest = build_manifest(session, version, [contact.id for contact in contacts])
        event_ids = []
        for contact in contacts:
            event, _created = ensure_event(
                session,
                version=version,
                contact=contact,
                manifest=manifest,
                mode="automatic",
                rule_id=rule_id,
                rule_version=rule_version,
            )
            event_ids.append(event.id)
        evaluation.report_version_id = version.id
        session.commit()

    for event_id in event_ids:
        execute_event(factory, settings, transport, event_id)

    with factory() as session:
        evaluation = session.get(NotificationRuleEvaluation, evaluation_id)
        assert evaluation is not None
        if evaluation.status == "skipped":
            return evaluation.status
        uncertain = False
        incomplete = False
        all_skipped = True
        skip_reason = None
        for event_id in event_ids:
            event = session.get(NotificationEvent, event_id)
            if event is None:
                incomplete = True
                all_skipped = False
                continue
            values = components(session, event.id)
            if event.status != "skipped":
                all_skipped = False
            elif skip_reason is None:
                skip_reason = next(
                    (row.error_code for row in values.values() if row.error_code),
                    "component_revalidation_failed",
                )
            if event.status in {"uncertain", "sending"} or any(
                row.status == "uncertain" for row in values.values()
            ):
                uncertain = True
            elif event.status != "accepted":
                incomplete = True
        if all_skipped:
            mark_evaluation(
                session,
                evaluation,
                status="skipped",
                reason_code=skip_reason or "component_revalidation_failed",
            )
        elif uncertain:
            mark_evaluation(session, evaluation, status="done", reason_code="delivery_uncertain")
        elif incomplete:
            mark_evaluation(session, evaluation, status="done", reason_code="delivery_partial")
        else:
            mark_evaluation(session, evaluation, status="done")
        session.commit()
        return evaluation.status


def retry_event(
    factory: sessionmaker[Session], settings: Settings, transport: TelegramTransport, event_id: str
) -> str:
    """Requeue definitive failures only; uncertain and in-flight results need explicit review."""
    with factory() as session:
        event = session.get(NotificationEvent, event_id)
        if event is None:
            raise NotificationError("event_not_found", "El evento no existe.")
        values = components(session, event.id)
        if any(row.status in {"uncertain", "requested"} for row in values.values()):
            raise NotificationError(
                "uncertain_requires_review",
                "Hay un componente incierto o en vuelo; exige revisión explícita.",
            )
        if event.status not in {"failed", "partial"}:
            raise NotificationError("retry_not_allowed", "El evento no admite reintento manual.")
        retryable = [
            row
            for row in values.values()
            if row.status == "failed"
            or (row.status == "skipped" and row.error_code == "summary_failed")
        ]
        if not retryable:
            raise NotificationError("retry_not_allowed", "No hay componentes reintentables.")
        for component in retryable:
            component.status = "prepared"
            component.error_code = None
            component.updated_at = utc_now_iso()
        event.status = "queued"
        session.commit()
    return execute_event(factory, settings, transport, event_id)


def run_pending_evaluations(
    factory: sessionmaker[Session],
    settings: Settings,
    transport: TelegramTransport,
    *,
    case_id: str | None = None,
    generation_slot: Any | None = None,
    limit: int = 20,
    chart_renderer: Any | None = None,
    pdf_renderer: Any | None = None,
    synthesis_generator: Any | None = None,
) -> list[str]:
    """Execute pending evaluations, optionally scoped to one case."""
    from secguard_advisor.notifications.evaluations import pending_ids

    results = []
    for evaluation_id in pending_ids(factory, case_id=case_id, limit=limit):
        results.append(
            execute_evaluation(
                factory,
                settings,
                transport,
                evaluation_id,
                generation_slot=generation_slot,
                chart_renderer=chart_renderer,
                pdf_renderer=pdf_renderer,
                synthesis_generator=synthesis_generator,
            )
        )
    return results


def recover_interrupted(factory: sessionmaker[Session]) -> int:
    """Mark in-flight requests as uncertain; never resend automatically."""
    with factory() as session:
        rows = list(
            session.scalars(
                select(NotificationComponent).where(NotificationComponent.status == "requested")
            )
        )
        for component in rows:
            component.status = "uncertain"
            component.error_code = "interrupted"
            component.updated_at = utc_now_iso()
            event = session.get(NotificationEvent, component.event_id)
            if event is not None:
                refresh_event_status(session, event)
        attempts = list(
            session.scalars(
                select(NotificationAttempt).where(NotificationAttempt.status == "requested")
            )
        )
        for attempt in attempts:
            attempt.status = "uncertain"
            attempt.finished_at = utc_now_iso()
            attempt.error_code = "interrupted"
        session.commit()
        return len(rows)
