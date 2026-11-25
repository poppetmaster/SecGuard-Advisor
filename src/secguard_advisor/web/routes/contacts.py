"""Contact, verification and case-authorization routes."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from secguard_advisor.cases.scope import (
    CaseNotFoundError,
    require_case,
    resolve_case_scope,
)
from secguard_advisor.notifications.channels.base import TelegramError
from secguard_advisor.notifications.channels.telegram import build_transport
from secguard_advisor.notifications.contacts import (
    CHAT_TYPE_LABELS,
    CONSENT_LABELS,
    CONTACT_STATUS_LABELS,
    PER_PAGE,
    authorize_case,
    contact_link_counts,
    contact_links_page,
    create_contact,
    destination_page,
    get_contact,
    list_contacts,
    mask_chat_id,
    set_active,
    set_consent,
    set_contact_status,
)
from secguard_advisor.notifications.errors import NotificationError
from secguard_advisor.notifications.verification import confirm_verification, start_verification
from secguard_advisor.web.navigation import Crumb, case_crumbs, page

router = APIRouter(tags=["contacts"])

ONLY_OPTIONS = ("", "authorized", "pending")


def _templates(request: Request):
    return request.app.state.templates


def _transport(request: Request):
    if request.app.state.telegram_transport is None:
        request.app.state.telegram_transport = build_transport(request.app.state.settings)
    return request.app.state.telegram_transport


def _not_found(request: Request, message: str):
    return _templates(request).TemplateResponse(
        request=request,
        name="errors/404.html",
        context={"message": message},
        status_code=404,
    )


def _page_state(page_number: int, total: int) -> tuple[int, int]:
    """Clamp the requested page to the available range and return both numbers."""
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    return min(max(1, page_number), total_pages), total_pages


def _page_href(page_number: int, params: dict[str, str]) -> str:
    values = {"page": str(page_number)}
    values.update({key: value for key, value in params.items() if value})
    return f"?{urlencode(values)}"


def _query_suffix(params: dict[str, str | int]) -> str:
    values = {key: str(value) for key, value in params.items() if value not in (None, "")}
    return f"?{urlencode(values)}" if values else ""


def _fail(session, exc: Exception) -> None:
    """Persist security-relevant state (attempts, lock, expiry) even on an error response."""
    if getattr(exc, "persist_state", False):
        session.commit()
    else:
        session.rollback()


def _contacts_view(
    session,
    request: Request,
    *,
    error: str | None = None,
    message: str | None = None,
    status: int = 200,
):
    contacts = list_contacts(session)
    link_counts = contact_link_counts(session, [contact.id for contact in contacts])
    rows = [
        {
            "id": contact.id,
            "alias": contact.alias,
            "chat_type": contact.chat_type,
            "chat_type_label": CHAT_TYPE_LABELS.get(contact.chat_type, contact.chat_type),
            "status_label": CONTACT_STATUS_LABELS.get(contact.status, contact.status),
            "consent_label": CONSENT_LABELS.get(contact.consent_status, contact.consent_status),
            "masked_chat": mask_chat_id(contact.chat_id),
            "status": contact.status,
            "consent_status": contact.consent_status,
            "can_select_verified": contact.verified_at is not None,
            "active": contact.active,
            "verified_at": contact.verified_at,
            "verified_by": contact.verified_by,
            "link_count": link_counts.get(contact.id, 0),
        }
        for contact in contacts
    ]
    return _templates(request).TemplateResponse(
        request=request,
        name="contacts/index.html",
        context={
            "contacts": rows,
            "error": error,
            "message": message,
            **page(
                title="Contactos y canales",
                section="contacts",
                crumbs=(Crumb("Administración"), Crumb("Contactos y canales")),
            ),
        },
        status_code=status,
    )


@router.get("/settings/contacts", response_class=HTMLResponse)
def contacts_index(request: Request):
    with request.app.state.session_factory() as session:
        return _contacts_view(session, request)


@router.get("/settings/contacts/{contact_id}/links", response_class=HTMLResponse)
def contacts_links_view(
    request: Request,
    contact_id: str,
    q: str = "",
    page_number: int = Query(1, alias="page"),
):
    with request.app.state.session_factory() as session:
        try:
            contact = get_contact(session, contact_id)
        except NotificationError as exc:
            return _not_found(request, exc.message)
        offset = (max(1, page_number) - 1) * PER_PAGE
        rows, total = contact_links_page(session, contact_id, q, offset, PER_PAGE)
        page_number, total_pages = _page_state(page_number, total)
        if offset != (page_number - 1) * PER_PAGE:
            offset = (page_number - 1) * PER_PAGE
            rows, total = contact_links_page(session, contact_id, q, offset, PER_PAGE)
        return _templates(request).TemplateResponse(
            request=request,
            name="contacts/links.html",
            context={
                "contact": {
                    "id": contact.id,
                    "alias": contact.alias,
                    "masked_chat": mask_chat_id(contact.chat_id),
                    "chat_type_label": CHAT_TYPE_LABELS.get(contact.chat_type, contact.chat_type),
                    "status_label": CONTACT_STATUS_LABELS.get(contact.status, contact.status),
                    "consent_label": CONSENT_LABELS.get(
                        contact.consent_status, contact.consent_status
                    ),
                    "active": contact.active,
                },
                "rows": rows,
                "q": q,
                "total": total,
                "page_number": page_number,
                "total_pages": total_pages,
                "prev_href": _page_href(page_number - 1, {"q": q}) if page_number > 1 else "",
                "next_href": (
                    _page_href(page_number + 1, {"q": q}) if page_number < total_pages else ""
                ),
                **page(
                    title="Vinculaciones",
                    section="contacts",
                    crumbs=(
                        Crumb("Administración"),
                        Crumb("Contactos y canales", "/settings/contacts"),
                        Crumb("Vinculaciones"),
                    ),
                ),
            },
        )


@router.get("/cases/{case_id}/destinations", response_class=HTMLResponse)
def case_destinations_view(
    request: Request,
    case_id: str,
    q: str = "",
    only: str = "",
    page_number: int = Query(1, alias="page"),
):
    with request.app.state.session_factory() as session:
        try:
            scope = resolve_case_scope(session, case_id)
            case = require_case(session, scope)
        except CaseNotFoundError:
            return _not_found(request, "No encontrado en este caso.")
        only = only if only in ONLY_OPTIONS else ""
        offset = (max(1, page_number) - 1) * PER_PAGE
        rows, total = destination_page(session, case_id, q, only, offset, PER_PAGE)
        page_number, total_pages = _page_state(page_number, total)
        if offset != (page_number - 1) * PER_PAGE:
            offset = (page_number - 1) * PER_PAGE
            rows, total = destination_page(session, case_id, q, only, offset, PER_PAGE)
        params = {"q": q, "only": only}
        return _templates(request).TemplateResponse(
            request=request,
            name="destinations/index.html",
            context={
                "case_id": case.id,
                "case_title": case.title,
                "rows": rows,
                "q": q,
                "only": only,
                "total": total,
                "page_number": page_number,
                "total_pages": total_pages,
                "prev_href": _page_href(page_number - 1, params) if page_number > 1 else "",
                "next_href": (
                    _page_href(page_number + 1, params) if page_number < total_pages else ""
                ),
                "form_query": _query_suffix({**params, "page": page_number}),
                **page(
                    title="Destinatarios",
                    section="destinations",
                    case_id=case.id,
                    case_title=case.title,
                    crumbs=case_crumbs(case.id, case.title, Crumb("Destinatarios")),
                ),
            },
        )


@router.post("/settings/contacts", response_class=HTMLResponse)
def contacts_create(
    request: Request,
    alias: str = Form(""),
    chat_id: str = Form(""),
    chat_type: str = Form("private"),
):
    with request.app.state.session_factory() as session:
        try:
            contact = create_contact(session, alias=alias, chat_id=chat_id, chat_type=chat_type)
            session.commit()
        except NotificationError as exc:
            session.rollback()
            return _contacts_view(session, request, error=exc.message, status=422)
        return RedirectResponse(f"/settings/contacts?created={contact.id}", status_code=303)


@router.post("/settings/contacts/{contact_id}/verification", response_class=HTMLResponse)
def contacts_start_verification(request: Request, contact_id: str):
    with request.app.state.session_factory() as session:
        try:
            start_verification(session, contact_id=contact_id, transport=_transport(request))
            session.commit()
        except (NotificationError, TelegramError) as exc:
            _fail(session, exc)
            return _contacts_view(session, request, error=exc.message, status=422)
        return _contacts_view(
            session, request, message="Código enviado. Pedí el código a quien controla el destino."
        )


@router.post("/settings/contacts/{contact_id}/verification/confirm", response_class=HTMLResponse)
def contacts_confirm_verification(
    request: Request,
    contact_id: str,
    code: str = Form(""),
    verified_by: str = Form(""),
):
    with request.app.state.session_factory() as session:
        try:
            confirm_verification(session, contact_id=contact_id, code=code, verified_by=verified_by)
            session.commit()
        except NotificationError as exc:
            _fail(session, exc)
            return _contacts_view(session, request, error=exc.message, status=422)
        return _contacts_view(session, request, message="Contacto verificado.")


@router.post("/settings/contacts/{contact_id}/consent", response_class=HTMLResponse)
def contacts_consent(
    request: Request,
    contact_id: str,
    status: str = Form("granted"),
    declared_by: str = Form(""),
):
    with request.app.state.session_factory() as session:
        try:
            set_consent(session, contact_id, status, declared_by=declared_by)
            session.commit()
        except NotificationError as exc:
            session.rollback()
            return _contacts_view(session, request, error=exc.message, status=422)
        return _contacts_view(session, request, message="Consentimiento actualizado.")


@router.post("/settings/contacts/{contact_id}/status", response_class=HTMLResponse)
def contacts_status(
    request: Request,
    contact_id: str,
    status: str | None = Form(None),
    active: str = Form(""),
):
    with request.app.state.session_factory() as session:
        try:
            # An omitted status keeps the persisted one; the form cannot erase or forge it.
            if status:
                set_contact_status(session, contact_id, status)
            set_active(session, contact_id, active == "on")
            session.commit()
        except NotificationError as exc:
            session.rollback()
            return _contacts_view(session, request, error=exc.message, status=422)
        return _contacts_view(session, request, message="Estado actualizado.")


@router.post("/cases/{case_id}/contacts/{contact_id}", response_class=HTMLResponse)
def contacts_case_link(
    request: Request,
    case_id: str,
    contact_id: str,
    authorized: str = Form(""),
    next: str = Form(""),
):
    with request.app.state.session_factory() as session:
        try:
            resolve_case_scope(session, case_id)
            authorize_case(
                session, contact_id=contact_id, case_id=case_id, authorized=authorized == "on"
            )
            session.commit()
        except (CaseNotFoundError, NotificationError) as exc:
            session.rollback()
            message = getattr(exc, "message", "No encontrado.")
            return _contacts_view(session, request, error=message, status=422)
        if next == "destinations":
            query = request.url.query
            target = f"/cases/{case_id}/destinations" + (f"?{query}" if query else "")
            return RedirectResponse(target, status_code=303)
        return _contacts_view(session, request, message="Vinculación actualizada.")
