"""Contacts, consent and case authorization for Telegram."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from secguard_advisor.db.models import Case, ContactCaseLink, ContactChannel, utc_now_iso
from secguard_advisor.notifications.errors import NotificationError

CHAT_ID_PATTERN = re.compile(r"^-?\d{3,64}$")
CONTACT_STATUSES = ("unverified", "verified", "revoked", "disabled")
CONSENT_STATUSES = ("pending", "granted", "revoked")
PER_PAGE = 20
CONTACT_STATUS_LABELS = {
    "unverified": "Sin verificar",
    "verified": "Verificado",
    "revoked": "Revocado",
    "disabled": "Desactivado",
}
CONSENT_LABELS = {"pending": "Pendiente", "granted": "Otorgado", "revoked": "Revocado"}
CHAT_TYPE_LABELS = {
    "private": "Privado",
    "group": "Grupo",
    "supergroup": "Supergrupo",
    "channel": "Canal",
}
ELIGIBILITY_REASON_LABELS = {
    "contact_unverified": "Contacto sin verificar o inactivo",
    "consent_missing": "Falta consentimiento",
    "case_not_authorized": "No autorizado para este caso",
}


def _like_pattern(value: str) -> str:
    """Escape user text so ``%`` and ``_`` are searched literally."""
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def chat_fingerprint(bot_id: str, chat_id: str) -> str:
    return hashlib.sha256(f"{bot_id}:{chat_id}".encode()).hexdigest()


def mask_chat_id(chat_id: str) -> str:
    digits = "".join(char for char in chat_id if char.isdigit())
    if len(digits) <= 4:
        return "••••"
    return f"••••{digits[-4:]}"


def normalize_chat_id(value: str) -> str:
    chat_id = (value or "").strip()
    if not CHAT_ID_PATTERN.fullmatch(chat_id):
        raise NotificationError("invalid_chat_id", "El identificador de chat no es válido.")
    return chat_id


def create_contact(
    session: Session,
    *,
    alias: str,
    chat_id: str,
    chat_type: str = "private",
    display_name: str | None = None,
) -> ContactChannel:
    clean_alias = (alias or "").strip()
    if not clean_alias:
        raise NotificationError("invalid_alias", "El alias es obligatorio.")
    clean_chat = normalize_chat_id(chat_id)
    if chat_type not in {"private", "group", "supergroup", "channel"}:
        raise NotificationError("invalid_chat_type", "El tipo de chat no es válido.")
    if session.scalar(
        select(ContactChannel).where(
            ContactChannel.channel == "telegram", ContactChannel.chat_id == clean_chat
        )
    ):
        raise NotificationError("duplicate_contact", "Ese destino ya está registrado.")
    contact = ContactChannel(
        alias=clean_alias,
        channel="telegram",
        chat_id=clean_chat,
        chat_type=chat_type,
        display_name=(display_name or "").strip() or None,
        status="unverified",
        consent_status="pending",
        active=False,
    )
    session.add(contact)
    session.flush()
    return contact


def list_contacts(session: Session) -> list[ContactChannel]:
    return list(session.scalars(select(ContactChannel).order_by(ContactChannel.alias)))


def contact_link_counts(session: Session, contact_ids: list[str]) -> dict[str, int]:
    """Persisted links per contact resolved in one grouped query, zero included."""
    counts = {contact_id: 0 for contact_id in contact_ids}
    if not contact_ids:
        return counts
    for contact_id, total in session.execute(
        select(ContactCaseLink.contact_id, func.count())
        .where(ContactCaseLink.contact_id.in_(contact_ids))
        .group_by(ContactCaseLink.contact_id)
    ).all():
        counts[contact_id] = total
    return counts


def contact_links_page(
    session: Session, contact_id: str, query: str, offset: int, limit: int
) -> tuple[list[tuple[Case, ContactCaseLink]], int]:
    """One page of persisted links of a contact joined to their case, plus the total."""
    condition = ContactCaseLink.contact_id == contact_id
    text = (query or "").strip()
    if text:
        condition = and_(condition, Case.title.ilike(_like_pattern(text), escape="\\"))
    total = (
        session.scalar(
            select(func.count())
            .select_from(ContactCaseLink)
            .join(Case, Case.id == ContactCaseLink.case_id)
            .where(condition)
        )
        or 0
    )
    rows = session.execute(
        select(Case, ContactCaseLink)
        .join(Case, Case.id == ContactCaseLink.case_id)
        .where(condition)
        .order_by(Case.title, Case.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return [(case, link) for case, link in rows], total


def destination_page(
    session: Session, case_id: str, query: str, only: str, offset: int, limit: int
) -> tuple[list[dict], int]:
    """One page of directory contacts with their authorization for one case."""
    link_condition = and_(
        ContactCaseLink.contact_id == ContactChannel.id, ContactCaseLink.case_id == case_id
    )
    conditions = []
    text = (query or "").strip()
    if text:
        pattern = _like_pattern(text)
        conditions.append(
            or_(
                ContactChannel.alias.ilike(pattern, escape="\\"),
                ContactChannel.chat_id.ilike(pattern, escape="\\"),
            )
        )
    if only == "authorized":
        conditions.append(ContactCaseLink.authorized.is_(True))
    elif only == "pending":
        conditions.append(
            or_(ContactCaseLink.contact_id.is_(None), ContactCaseLink.authorized.is_(False))
        )
    total = (
        session.scalar(
            select(func.count())
            .select_from(ContactChannel)
            .outerjoin(ContactCaseLink, link_condition)
            .where(*conditions)
        )
        or 0
    )
    rows = session.execute(
        select(ContactChannel, ContactCaseLink)
        .outerjoin(ContactCaseLink, link_condition)
        .where(*conditions)
        .order_by(ContactChannel.alias, ContactChannel.id)
        .offset(offset)
        .limit(limit)
    ).all()
    destinations = []
    for contact, link in rows:
        authorized = link is not None and link.authorized
        reason = eligibility_reason(contact, authorized=authorized)
        destinations.append(
            {
                "id": contact.id,
                "alias": contact.alias,
                "masked_chat": mask_chat_id(contact.chat_id),
                "chat_type_label": CHAT_TYPE_LABELS.get(contact.chat_type, contact.chat_type),
                "status_label": CONTACT_STATUS_LABELS.get(contact.status, contact.status),
                "consent_label": CONSENT_LABELS.get(contact.consent_status, contact.consent_status),
                "active": contact.active,
                "authorized": authorized,
                "reason": reason,
                "reason_label": ELIGIBILITY_REASON_LABELS.get(reason) if reason else None,
            }
        )
    return destinations, total


def get_contact(session: Session, contact_id: str) -> ContactChannel:
    contact = session.get(ContactChannel, contact_id)
    if contact is None:
        raise NotificationError("contact_not_found", "El contacto no existe.")
    return contact


def set_contact_status(session: Session, contact_id: str, status: str) -> ContactChannel:
    if status not in CONTACT_STATUSES:
        raise NotificationError("invalid_contact_status", "El estado del contacto no es válido.")
    contact = get_contact(session, contact_id)
    if status == "verified" and contact.verified_at is None:
        raise NotificationError(
            "contact_unverified", "La verificación solo la registra el desafío."
        )
    contact.status = status
    if status in {"revoked", "disabled"}:
        contact.active = False
    contact.updated_at = utc_now_iso()
    session.flush()
    return contact


def set_consent(
    session: Session, contact_id: str, status: str, *, declared_by: str
) -> ContactChannel:
    if status not in CONSENT_STATUSES:
        raise NotificationError("invalid_consent", "El consentimiento no es válido.")
    contact = get_contact(session, contact_id)
    contact.consent_status = status
    contact.consent_at = utc_now_iso() if status == "granted" else None
    if status == "revoked":
        contact.active = False
    contact.updated_at = utc_now_iso()
    session.flush()
    return contact


def set_active(session: Session, contact_id: str, active: bool) -> ContactChannel:
    contact = get_contact(session, contact_id)
    if active and contact.status != "verified":
        raise NotificationError("contact_unverified", "No se activa un contacto sin verificar.")
    if active and contact.consent_status != "granted":
        raise NotificationError("consent_missing", "No se activa un contacto sin consentimiento.")
    contact.active = active
    contact.updated_at = utc_now_iso()
    session.flush()
    return contact


def authorize_case(
    session: Session, *, contact_id: str, case_id: str, authorized: bool
) -> ContactCaseLink:
    get_contact(session, contact_id)
    if session.get(Case, case_id) is None:
        raise NotificationError("case_not_found", "El caso no existe.")
    link = session.get(ContactCaseLink, (contact_id, case_id))
    if link is None:
        link = ContactCaseLink(contact_id=contact_id, case_id=case_id, authorized=authorized)
        session.add(link)
    else:
        link.authorized = authorized
    session.flush()
    return link


def case_link(session: Session, contact_id: str, case_id: str) -> ContactCaseLink | None:
    return session.get(ContactCaseLink, (contact_id, case_id))


def _contact_reason(contact: ContactChannel) -> str | None:
    """Contact-level reason, independent of any case authorization."""
    if contact.status != "verified":
        return "contact_unverified"
    if contact.consent_status != "granted":
        return "consent_missing"
    if not contact.active:
        return "contact_unverified"
    return None


def eligibility_reason(contact: ContactChannel, *, authorized: bool) -> str | None:
    """Safe reason why a contact cannot receive a report, without database access.

    Mirrors the guard order of :func:`eligibility_error` so a page can label every
    row from an already loaded contact and link.
    """
    reason = _contact_reason(contact)
    if reason is not None:
        return reason
    return None if authorized else "case_not_authorized"


def eligibility_error(session: Session, *, contact: ContactChannel, case_id: str) -> str | None:
    """Return the safe reason why a contact cannot receive a report, or ``None``."""
    reason = _contact_reason(contact)
    if reason is not None:
        return reason
    link = case_link(session, contact.id, case_id)
    return eligibility_reason(contact, authorized=link is not None and link.authorized)


def is_eligible(session: Session, *, contact: ContactChannel, case_id: str) -> bool:
    return eligibility_error(session, contact=contact, case_id=case_id) is None


def eligible_contacts(session: Session, case_id: str) -> list[ContactChannel]:
    return [
        contact
        for contact in list_contacts(session)
        if is_eligible(session, contact=contact, case_id=case_id)
    ]


@dataclass(frozen=True, slots=True)
class ContactView:
    id: str
    alias: str
    chat_type: str
    masked_chat: str
    status: str
    consent_status: str
    active: bool
    verified_at: str | None
    verified_by: str | None
    cases: tuple[str, ...]
