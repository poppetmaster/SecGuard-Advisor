"""Only a confirmed import enqueues rule evaluations, in the same transaction."""

from __future__ import annotations

from sqlalchemy import select
from tests.fixtures.notifications import (
    FIXTURES,
    make_eligible_contact,
    make_rule,
    stage_and_confirm,
    stage_import,
)

from secguard_advisor.db.models import NotificationRuleEvaluation, QualysImport, utc_now_iso
from secguard_advisor.notifications.evaluations import enqueue_confirmed_import
from secguard_advisor.vulnerabilities.service import QualysImportService


def test_confirm_enqueues_and_cancel_does_not(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    service = QualysImportService(report_context.session_factory, report_context.settings)

    cancelled_id = stage_import(report_context)
    service.cancel_import(report_context.case_id, cancelled_id)
    with report_context.session_factory() as session:
        assert session.scalar(select(NotificationRuleEvaluation)) is None

    confirmed_id = stage_and_confirm(report_context)
    with report_context.session_factory() as session:
        evaluation = session.scalar(select(NotificationRuleEvaluation))
        assert evaluation is not None
        assert evaluation.import_id == confirmed_id
        assert evaluation.status == "pending"


def test_repeated_confirmation_does_not_duplicate(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    service = QualysImportService(report_context.session_factory, report_context.settings)
    import_id = stage_and_confirm(report_context)
    again = service.confirm_import(report_context.case_id, import_id)
    assert again.idempotent is True
    with report_context.session_factory() as session:
        assert len(list(session.scalars(select(NotificationRuleEvaluation)))) == 1


def test_rollback_removes_evaluations_with_the_confirmation(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    import_id = stage_import(report_context)
    with report_context.session_factory() as session:
        record = session.get(QualysImport, import_id)
        record.status = "confirmed"
        record.confirmed_at = utc_now_iso()
        record.confirmed_sequence = 99
        record.expires_at = None
        session.flush()
        created = enqueue_confirmed_import(session, record)
        assert len(created) == 1
        session.rollback()
    with report_context.session_factory() as session:
        assert session.get(NotificationRuleEvaluation, created[0]) is None
        assert session.get(QualysImport, import_id).status == "staged"


def test_identical_reimport_does_not_reevaluate(report_context) -> None:
    contact, _ = make_eligible_contact(report_context)
    make_rule(report_context, [contact.id], activate=True)
    service = QualysImportService(report_context.session_factory, report_context.settings)
    first_id = stage_and_confirm(report_context)
    second = service.stage_import(
        report_context.case_id,
        "qualys_synthetic_valid.csv",
        (FIXTURES / "qualys_synthetic_valid.csv").read_bytes(),
        manifest_path=FIXTURES / "qualys_synthetic_manifest.json",
    )
    assert second.idempotent is True
    assert second.import_record.id == first_id
    with report_context.session_factory() as session:
        assert len(list(session.scalars(select(NotificationRuleEvaluation)))) == 1
