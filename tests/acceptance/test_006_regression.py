"""Regression smoke for 001-005 pages alongside 006 after the Corte C changes."""

from __future__ import annotations

from fastapi.testclient import TestClient
from tests.fixtures.notifications import make_eligible_contact

from secguard_advisor.web.app import create_app


def test_existing_and_new_sections_render(report_context) -> None:
    make_eligible_contact(report_context)
    case_id = report_context.case_id
    routes = [
        "/cases",
        "/cases/new",
        f"/cases/{case_id}",
        f"/cases/{case_id}/documents",
        f"/cases/{case_id}/vulnerabilities",
        f"/cases/{case_id}/reports",
        f"/cases/{case_id}/chat",
        f"/cases/{case_id}/notifications",
        f"/cases/{case_id}/notification-rules",
        "/settings/ai",
        "/settings/ai/usage",
        "/settings/contacts",
    ]
    with TestClient(create_app(report_context.settings, ollama_probe=lambda: False)) as client:
        for route in routes:
            response = client.get(route)
            assert response.status_code == 200, route
            assert "Traceback" not in response.text
