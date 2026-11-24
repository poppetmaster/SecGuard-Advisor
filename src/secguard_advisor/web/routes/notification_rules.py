"""Automatic notification rule routes."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from secguard_advisor.cases.scope import CaseNotFoundError, require_case, resolve_case_scope
from secguard_advisor.db.models import QualysImport
from secguard_advisor.notifications.channels.base import TelegramError
from secguard_advisor.notifications.channels.telegram import build_transport
from secguard_advisor.notifications.contacts import eligible_contacts, mask_chat_id
from secguard_advisor.notifications.errors import NotificationError
from secguard_advisor.notifications.evaluations import (
    STALE_CLAIM,
    RecoverySummary,
    list_evaluations,
    recover_stale_claims,
)
from secguard_advisor.notifications.executor import run_pending_evaluations
from secguard_advisor.notifications.rules import (
    activate_rule,
    active_rule,
    create_rule,
    deactivate_rule,
    default_policy,
    list_rules,
    rule_view,
)
from secguard_advisor.web.navigation import Crumb, case_crumbs, page

router = APIRouter(tags=["notification-rules"])

RULE_STATUS_LABELS = {
    "draft": "Borrador (desactivada)",
    "active": "Activa",
    "disabled": "Desactivada",
    "superseded": "Sustituida por una versión nueva",
}
SYNTHESIS_LABELS = {
    "factual_only": "Solo factual (sin IA)",
    "ai_if_budget": "IA si hay autorización y presupuesto",
}
EVALUATION_LABELS = {
    "pending": "Pendiente",
    "claimed": "En proceso",
    "done": "Terminada",
    "skipped": "Omitida",
    "failed": "Fallida",
}
EXPLOITABILITY_LABELS = {
    "positive": "Positiva",
    "negative_no_info": "Negativa o sin información",
    "indeterminate": "Indeterminada",
}
STATUS_GROUP_LABELS = {
    "pending_known": "Pendientes",
    "fixed": "Fixed (antecedente)",
    "manual_review": "Revisión manual",
}
DETAIL_LABELS = {"executive": "Ejecutivo", "technical": "Técnico"}


def condition_lines(filters: dict) -> list[str]:
    lines = []
    if filters.get("asset"):
        lines.append(f"Activo: {filters['asset']}")
    if filters.get("qid"):
        lines.append(f"QID: {filters['qid']}")
    if filters.get("cve"):
        lines.append(f"CVE: {filters['cve']}")
    if filters.get("severity_level"):
        lines.append(f"Severidad: nivel {filters['severity_level']}")
    if filters.get("exploitability"):
        lines.append(f"Explotabilidad: {EXPLOITABILITY_LABELS.get(filters['exploitability'])}")
    if filters.get("malware"):
        lines.append(f"Malware: {EXPLOITABILITY_LABELS.get(filters['malware'])}")
    if filters.get("status_group"):
        lines.append(f"Estado: {STATUS_GROUP_LABELS.get(filters['status_group'])}")
    if filters.get("priority") is True:
        lines.append("Prioridad conjunta: ambos indicadores positivos")
    elif filters.get("priority") is False:
        lines.append("Prioridad conjunta: no ambos positivos")
    return lines or ["Sin filtros: incluye toda la instantánea confirmada"]


def policy_lines(policy: dict) -> list[str]:
    aliases = "sí" if policy.get("include_aliases") else "no"
    return [
        f"Detalle: {DETAIL_LABELS.get(policy.get('detail_level'), policy.get('detail_level'))}",
        f"Alias de activos: {aliases}",
        "IP, nombres internos y Results: excluidos",
        "Título del caso: excluido",
    ]


REASON_LABELS = {
    "rule_inactive": "La regla dejó de estar activa",
    "rule_disabled": "La regla fue desactivada",
    "rule_content_changed": "El contenido de la regla cambió",
    "import_not_confirmed": "La importación no está confirmada",
    "snapshot_not_confirmed": "La instantánea no está confirmada",
    "contact_unverified": "Sin destinatarios elegibles",
    "delivery_partial": "Entrega parcial",
    "delivery_uncertain": "Entrega incierta; requiere revisión",
    "no_matching_records": "Sin registros que cumplan las condiciones",
    "recovery_exhausted": "Recuperación agotada; requiere revisión",
    "generation_failed": "No se pudo generar el informe",
    "manifest_mismatch": "El contenido o los destinatarios cambiaron",
    "consent_missing": "Sin consentimiento vigente",
    "case_not_authorized": "Sin autorización para el caso",
    "document_render_failed": "PDF no disponible",
    "pdf_integrity_mismatch": "El PDF no coincide con el aprobado",
}


def _templates(request: Request):
    return request.app.state.templates


def _case(request: Request, case_id: str):
    with request.app.state.session_factory() as session:
        scope = resolve_case_scope(session, case_id)
        case = require_case(session, scope)
        return case.id, case.title


def _not_found(request: Request):
    return _templates(request).TemplateResponse(
        request=request,
        name="errors/404.html",
        context={"message": "No encontrado."},
        status_code=404,
    )


def _transport(request: Request):
    if request.app.state.telegram_transport is None:
        request.app.state.telegram_transport = build_transport(request.app.state.settings)
    return request.app.state.telegram_transport


def _claim_is_stale(evaluation) -> bool:
    if evaluation.status != "claimed" or not evaluation.claimed_at:
        return False
    claimed_at = datetime.fromisoformat(evaluation.claimed_at)
    return claimed_at < datetime.now(UTC) - STALE_CLAIM


def _evaluation_note(evaluation) -> str:
    if evaluation.status == "claimed":
        return (
            "Reclamación vencida; procesá pendientes"
            if _claim_is_stale(evaluation)
            else "Ejecución vigente"
        )
    if evaluation.status == "pending":
        return "Pendiente de procesar"
    if evaluation.status == "failed" and evaluation.error_code == "recovery_exhausted":
        return "Recuperación agotada; requiere revisión"
    if evaluation.status == "done" and evaluation.reason_code == "delivery_uncertain":
        return "Entrega incierta; requiere revisión"
    if evaluation.status == "done" and evaluation.reason_code == "delivery_partial":
        return "Entrega parcial"
    return ""


def _processing_message(summary: RecoverySummary, results: list[str], evaluations: list) -> str:
    parts: list[str] = []
    if summary.recovered:
        parts.append(f"{summary.recovered} evaluación(es) recuperada(s) para reintento")
    if summary.exhausted:
        parts.append(
            f"{summary.exhausted} evaluación(es) con recuperación agotada; requieren revisión"
        )
    if results:
        done = sum(1 for result in results if result == "done")
        skipped = sum(1 for result in results if result == "skipped")
        failed = sum(1 for result in results if result == "failed")
        parts.append(
            f"Procesadas: {len(results)} (terminadas {done}, omitidas {skipped}, fallidas {failed})"
        )
    if not parts:
        parts.append("No había evaluaciones pendientes ni reclamaciones vencidas")
    pending = sum(1 for evaluation in evaluations if evaluation.status == "pending")
    running = sum(
        1
        for evaluation in evaluations
        if evaluation.status == "claimed" and not _claim_is_stale(evaluation)
    )
    exhausted = sum(
        1
        for evaluation in evaluations
        if evaluation.status == "failed" and evaluation.error_code == "recovery_exhausted"
    )
    uncertain = sum(
        1
        for evaluation in evaluations
        if evaluation.status == "done" and evaluation.reason_code == "delivery_uncertain"
    )
    if pending:
        parts.append(f"Pendientes: {pending}")
    if running:
        parts.append(f"En ejecución vigente: {running}")
    if exhausted:
        parts.append(f"Recuperación agotada: {exhausted}")
    if uncertain:
        parts.append(f"Entrega incierta: {uncertain}")
    return "; ".join(parts) + "."


def _filters_from_form(
    *,
    asset: str,
    qid: str,
    cve: str,
    severity_level: str,
    exploitability: str,
    malware: str,
    priority: str,
    status_group: str,
) -> dict:
    return {
        "asset": asset,
        "qid": qid,
        "cve": cve,
        "severity_level": severity_level,
        "exploitability": exploitability,
        "malware": malware,
        "priority": priority,
        "status_group": status_group,
    }


def _rules_context(
    session,
    request: Request,
    case_id: str,
    *,
    error: str | None = None,
    message: str | None = None,
    status: int = 200,
):
    case_id, case_title = _case(request, case_id)
    rules = list_rules(session, case_id)
    rules_by_id = {rule.id: rule for rule in rules}
    evaluations = list_evaluations(session, case_id)
    grouped: dict[str, list] = {}
    evaluation_rows = []
    for evaluation in evaluations:
        grouped.setdefault(evaluation.rule_id, []).append(evaluation)
        rule = rules_by_id.get(evaluation.rule_id)
        import_record = session.get(QualysImport, evaluation.import_id)
        evaluation_rows.append(
            {
                "id": evaluation.id,
                "rule_id": evaluation.rule_id,
                "rule_version": rule.version if rule else "—",
                "import_sequence": import_record.confirmed_sequence if import_record else None,
                "import_id": evaluation.import_id,
                "status": evaluation.status,
                "status_label": EVALUATION_LABELS.get(evaluation.status, evaluation.status),
                "status_note": _evaluation_note(evaluation),
                "recovery_attempts": evaluation.recovery_attempts,
                "reason_label": REASON_LABELS.get(
                    evaluation.reason_code or evaluation.error_code or "",
                    evaluation.reason_code or evaluation.error_code or "",
                ),
                "report_version_id": evaluation.report_version_id,
                "created_at": evaluation.created_at,
                "finished_at": evaluation.finished_at,
            }
        )
    views = []
    for rule in rules:
        detail = rule_view(session, rule)
        views.append(
            {
                "rule": rule,
                "version": rule.version,
                "status_label": RULE_STATUS_LABELS.get(rule.status, rule.status),
                "synthesis_label": SYNTHESIS_LABELS.get(
                    rule.synthesis_policy, rule.synthesis_policy
                ),
                "contacts": [
                    {
                        "id": contact.id,
                        "alias": contact.alias,
                        "masked_chat": mask_chat_id(contact.chat_id),
                    }
                    for contact in detail.contacts
                ],
                "conditions": detail.conditions.get("filters", {}),
                "condition_lines": condition_lines(detail.conditions.get("filters", {})),
                "content_policy": detail.content_policy,
                "policy_lines": policy_lines(detail.content_policy),
                "evaluations": grouped.get(rule.id, []),
            }
        )
    contacts = [
        {"id": contact.id, "alias": contact.alias, "masked_chat": mask_chat_id(contact.chat_id)}
        for contact in eligible_contacts(session, case_id)
    ]
    current = active_rule(session, case_id)
    return {
        "case_id": case_id,
        "case_title": case_title,
        "rules": views,
        "evaluations": evaluation_rows,
        "contacts": contacts,
        "current_rule_id": current.id if current else None,
        "default_policy": default_policy(),
        "error": error,
        "message": message,
        **page(
            title="Reglas automáticas",
            section="rules",
            case_id=case_id,
            case_title=case_title,
            crumbs=case_crumbs(case_id, case_title, Crumb("Reglas automáticas")),
        ),
    }


def _render(session, request: Request, case_id: str, *, error=None, message=None, status=200):
    context = _rules_context(session, request, case_id, error=error, message=message, status=status)
    return _templates(request).TemplateResponse(
        request=request,
        name="notifications/rules.html",
        context={**context, "wide": True},
        status_code=status,
    )


@router.get("/cases/{case_id}/notification-rules", response_class=HTMLResponse)
def rules_index(request: Request, case_id: str):
    try:
        with request.app.state.session_factory() as session:
            return _render(session, request, case_id)
    except CaseNotFoundError:
        return _not_found(request)


@router.post("/cases/{case_id}/notification-rules", response_class=HTMLResponse)
def rules_create(
    request: Request,
    case_id: str,
    contact_ids: list[str] = Form([]),  # noqa: B008
    synthesis_policy: str = Form("factual_only"),
    detail_level: str = Form("executive"),
    include_aliases: str = Form("on"),
    author_declared: str = Form(""),
    asset: str = Form(""),
    qid: str = Form(""),
    cve: str = Form(""),
    severity_level: str = Form(""),
    exploitability: str = Form(""),
    malware: str = Form(""),
    priority: str = Form(""),
    status_group: str = Form(""),
):
    filters = _filters_from_form(
        asset=asset,
        qid=qid,
        cve=cve,
        severity_level=severity_level,
        exploitability=exploitability,
        malware=malware,
        priority=priority,
        status_group=status_group,
    )
    content_policy = {
        "detail_level": detail_level,
        "include_aliases": include_aliases == "on",
    }
    try:
        with request.app.state.session_factory() as session:
            rule = create_rule(
                session,
                case_id=case_id,
                contact_ids=contact_ids,
                filters=filters,
                content_policy=content_policy,
                synthesis_policy=synthesis_policy,
                author=author_declared,
            )
            session.commit()
            rule_id = rule.id
    except CaseNotFoundError:
        return _not_found(request)
    except NotificationError as exc:
        with request.app.state.session_factory() as session:
            return _render(
                session,
                request,
                case_id,
                error=exc.message,
                status=409 if exc.code in {"rule_content_changed"} else 422,
            )
    return RedirectResponse(
        f"/cases/{case_id}/notification-rules?created={rule_id}", status_code=303
    )


@router.post("/cases/{case_id}/notification-rules/{rule_id}/activate", response_class=HTMLResponse)
def rules_activate(
    request: Request,
    case_id: str,
    rule_id: str,
    author_declared: str = Form(""),
):
    try:
        with request.app.state.session_factory() as session:
            activate_rule(session, case_id=case_id, rule_id=rule_id, author=author_declared)
            session.commit()
            context = _rules_context(
                session,
                request,
                case_id,
                message=(
                    "Regla activada. Autoriza envíos futuros que coincidan con sus condiciones."
                ),
            )
    except CaseNotFoundError:
        return _not_found(request)
    except NotificationError as exc:
        with request.app.state.session_factory() as session:
            return _render(
                session,
                request,
                case_id,
                error=exc.message,
                status=409 if exc.code in {"rule_content_changed", "rule_not_activatable"} else 422,
            )
    return _templates(request).TemplateResponse(
        request=request,
        name="notifications/rules.html",
        context={**context, "wide": True},
    )


@router.post(
    "/cases/{case_id}/notification-rules/{rule_id}/deactivate", response_class=HTMLResponse
)
def rules_deactivate(request: Request, case_id: str, rule_id: str):
    try:
        with request.app.state.session_factory() as session:
            deactivate_rule(session, case_id=case_id, rule_id=rule_id)
            session.commit()
            context = _rules_context(
                session,
                request,
                case_id,
                message="Regla desactivada. No se realizarán nuevas entregas.",
            )
    except CaseNotFoundError:
        return _not_found(request)
    except NotificationError as exc:
        with request.app.state.session_factory() as session:
            return _render(
                session,
                request,
                case_id,
                error=exc.message,
                status=409 if exc.code == "rule_not_activatable" else 422,
            )
    return _templates(request).TemplateResponse(
        request=request,
        name="notifications/rules.html",
        context={**context, "wide": True},
    )


@router.post("/cases/{case_id}/notification-rules/process", response_class=HTMLResponse)
def rules_process(request: Request, case_id: str):
    try:
        case_id, _case_title = _case(request, case_id)
        transport = _transport(request)
    except CaseNotFoundError:
        return _not_found(request)
    except TelegramError as exc:
        with request.app.state.session_factory() as session:
            return _render(
                session,
                request,
                case_id,
                error=f"No se pudo preparar el transporte: {exc.message}",
                status=503,
            )
    factory = request.app.state.session_factory
    summary = recover_stale_claims(factory, case_id=case_id)
    try:
        results = run_pending_evaluations(
            factory,
            request.app.state.settings,
            transport,
            case_id=case_id,
            generation_slot=request.app.state.generation_slot,
        )
    except CaseNotFoundError:
        return _not_found(request)
    with factory() as session:
        evaluations = list_evaluations(session, case_id)
        return _render(
            session,
            request,
            case_id,
            message=_processing_message(summary, results, evaluations),
        )
