"""Capture 007 demonstration screenshots from a running instance."""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from playwright.sync_api import sync_playwright

DEMO_TITLE = "Operaciones de ciberseguridad (demostración)"


def _lookup(storage_dir: Path) -> tuple[str | None, str | None, int | None]:
    database = storage_dir / "secguard.sqlite3"
    if not database.is_file():
        return None, None, None
    uri = f"file:{database}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as connection:
            row = connection.execute(
                "SELECT id FROM cases WHERE title = ? LIMIT 1", (DEMO_TITLE,)
            ).fetchone()
            if row is None:
                return None, None, None
            case_id = str(row[0])
            report = connection.execute(
                "SELECT report_id, version_number FROM report_versions "
                "WHERE case_id = ? AND status = 'ready' "
                "ORDER BY created_at DESC LIMIT 1",
                (case_id,),
            ).fetchone()
    except sqlite3.DatabaseError:
        return None, None, None
    if report is None:
        return case_id, None, None
    return case_id, str(report[0]), int(report[1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--storage-dir", type=Path, default=Path("demo-007"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/evidencia/007-aceptacion-integrada-demo/capturas"),
    )
    args = parser.parse_args()
    case_id, report_id, version = _lookup(args.storage_dir)
    if case_id is None:
        print("no se encontró el caso general de demostración en la base indicada.")
        return 2
    args.output.mkdir(parents=True, exist_ok=True)
    base = args.base_url.rstrip("/")
    pages = [
        ("01-caso.png", f"/cases/{case_id}"),
        ("02-documentos.png", f"/cases/{case_id}/documents"),
        ("03-consulta.png", f"/cases/{case_id}/chat"),
        ("04-vulnerabilidades.png", f"/cases/{case_id}/vulnerabilities"),
    ]
    if report_id is not None and version is not None:
        pages.extend(
            [
                ("05-informe.png", f"/cases/{case_id}/reports/{report_id}/versions/{version}"),
                ("06-notificaciones.png", f"/cases/{case_id}/notifications"),
            ]
        )
    pages.append(("07-reglas.png", f"/cases/{case_id}/notification-rules"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        for filename, path in pages:
            page.goto(f"{base}{path}", wait_until="networkidle")
            page.screenshot(path=str(args.output / filename), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{base}/cases/{case_id}", wait_until="networkidle")
        page.screenshot(path=str(args.output / "08-caso-mobile.png"), full_page=True)
        page.goto(f"{base}/cases/{case_id}/notification-rules", wait_until="networkidle")
        page.screenshot(path=str(args.output / "09-reglas-mobile.png"), full_page=True)
        browser.close()
    print(f"capturas en {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
