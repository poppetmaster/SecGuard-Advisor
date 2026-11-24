"""Render the architecture SVG to a print-friendly PNG with local Chrome."""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--svg",
        type=Path,
        default=Path("docs/presentacion/imagenes/14-arquitectura.svg"),
    )
    parser.add_argument(
        "--png",
        type=Path,
        default=Path("docs/presentacion/imagenes/14-arquitectura.png"),
    )
    args = parser.parse_args()
    svg = args.svg.read_text(encoding="utf-8")
    args.png.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 720}, device_scale_factor=2)
        page.set_content(
            f"<html><body style='margin:0;background:#ffffff'>{svg}</body></html>",
            wait_until="load",
        )
        page.locator("svg").screenshot(path=str(args.png))
        browser.close()
    print(f"diagrama en {args.png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
