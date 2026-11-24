"""Durable evaluation outbox for automatic rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from secguard_advisor.db.models import (
    NotificationRule,
    NotificationRuleEvaluation,
    QualysImport,
    new_id,
    utc_now_iso,
)
from secguard_advisor.notifications.errors import NotificationError

STALE_CLAIM = timedelta(seconds=120)


@dataclass(frozen=True, slots=True)
class RecoverySummary:
    recovered: int = 0
    exhausted: int = 0


def enqueue_confirmed_import(session: Session, record: QualysImport) -> list[str]:
    """Create one evaluation per active case rule inside the confirmation transaction.

    Only a confirmed import enqueues. The caller owns the transaction, so a rollback removes the
    evaluations with the confirmation.
    """
    if record.status != "confirmed":
        return []
    rules = list(
        session.scalars(
            select(NotificationRule).where(
                NotificationRule.case_id == record.case_id,
                NotificationRule.status == "active",
            )
        )
    )
    created: list[str] = []
    for rule in rules:
        existing = session.scalar(
            select(NotificationRuleEvaluation.id).where(
                NotificationRuleEvaluation.rule_id == rule.id,
                NotificationRuleEvaluation.import_id == record.id,
            )
        )
        if existing is not None:
            continue
        evaluation_id = new_id()
        session.add(
            NotificationRuleEvaluation(
                id=evaluation_id,
                case_id=record.case_id,
                import_id=record.id,
                rule_id=rule.id,
                generation_key=f"auto:{evaluation_id}",
                status="pending",
            )
        )
        created.append(evaluation_id)
    if created:
        session.flush()
    return created


def claim_evaluation(session: Session, evaluation_id: str) -> bool:
    """Atomically move one evaluation ``pending → claimed`` before any generation."""
    result = session.execute(
        update(NotificationRuleEvaluation)
        .where(
            NotificationRuleEvaluation.id == evaluation_id,
            NotificationRuleEvaluation.status == "pending",
        )
        .values(status="claimed", claimed_at=utc_now_iso(), reason_code=None, error_code=None)
        .execution_options(synchronize_session="fetch")
    )
    return result.rowcount == 1


def get_evaluation(
    session: Session, case_id: str, evaluation_id: str
) -> NotificationRuleEvaluation:
    evaluation = session.scalar(
        select(NotificationRuleEvaluation).where(
            NotificationRuleEvaluation.id == evaluation_id,
            NotificationRuleEvaluation.case_id == case_id,
        )
    )
    if evaluation is None:
        raise NotificationError("evaluation_not_found", "La evaluación no existe en este caso.")
    return evaluation


def list_evaluations(
    session: Session, case_id: str, *, rule_id: str | None = None
) -> list[NotificationRuleEvaluation]:
    query = select(NotificationRuleEvaluation).where(NotificationRuleEvaluation.case_id == case_id)
    if rule_id:
        query = query.where(NotificationRuleEvaluation.rule_id == rule_id)
    return list(session.scalars(query.order_by(NotificationRuleEvaluation.created_at.desc())))


def mark_evaluation(
    session: Session,
    evaluation: NotificationRuleEvaluation,
    *,
    status: str,
    reason_code: str | None = None,
    error_code: str | None = None,
    report_version_id: str | None = None,
) -> NotificationRuleEvaluation:
    evaluation.status = status
    evaluation.reason_code = reason_code
    evaluation.error_code = error_code
    if report_version_id is not None:
        evaluation.report_version_id = report_version_id
    if status in {"done", "skipped", "failed"}:
        evaluation.finished_at = utc_now_iso()
    session.flush()
    return evaluation


def pending_ids(
    factory: sessionmaker[Session], *, case_id: str | None = None, limit: int = 20
) -> list[str]:
    query = select(NotificationRuleEvaluation.id).where(
        NotificationRuleEvaluation.status == "pending"
    )
    if case_id:
        query = query.where(NotificationRuleEvaluation.case_id == case_id)
    with factory() as session:
        return list(
            session.scalars(query.order_by(NotificationRuleEvaluation.created_at).limit(limit))
        )


def recover_stale_claims(
    factory: sessionmaker[Session],
    *,
    case_id: str | None = None,
    now: datetime | None = None,
) -> RecoverySummary:
    """Recover an interrupted claim once; a second interruption ends as failed.

    Only the evaluation is touched. Delivery components keep their state, so an accepted,
    requested or uncertain component is never reset or resent.
    """
    current = now or datetime.now(UTC)
    cutoff = (current - STALE_CLAIM).isoformat()
    recovered = 0
    exhausted = 0
    with factory() as session:
        query = select(NotificationRuleEvaluation).where(
            NotificationRuleEvaluation.status == "claimed",
            NotificationRuleEvaluation.claimed_at.is_not(None),
            NotificationRuleEvaluation.claimed_at < cutoff,
        )
        if case_id:
            query = query.where(NotificationRuleEvaluation.case_id == case_id)
        for evaluation in session.scalars(query):
            if evaluation.recovery_attempts < 1:
                evaluation.status = "pending"
                evaluation.claimed_at = None
                evaluation.recovery_attempts = 1
                recovered += 1
            else:
                evaluation.status = "failed"
                evaluation.error_code = "recovery_exhausted"
                evaluation.finished_at = current.isoformat()
                exhausted += 1
        session.commit()
    return RecoverySummary(recovered=recovered, exhausted=exhausted)
