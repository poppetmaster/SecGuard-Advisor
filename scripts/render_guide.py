"""Render the 007 study guide to a local PDF with embedded images."""

from __future__ import annotations

import argparse
import base64
import hashlib
import mimetypes
import re
from pathlib import Path

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright

from secguard_advisor.config import get_settings
from secguard_advisor.reports.render import render_pdf

IMAGE_RE = re.compile(r'(<img[^>]+src=")([^"]+)(")')
TEMPLATE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<style>
  @page {{ size: A4; margin: 14mm; }}
  body {{ font-family: "Helvetica Neue", Arial, sans-serif; color: #0f172a;
         font-size: 10.5pt; line-height: 1.45; }}
  h1 {{ font-size: 22pt; margin: 0 0 8pt; }}
  h2 {{ font-size: 15pt; margin: 18pt 0 6pt; page-break-after: avoid; }}
  h3 {{ font-size: 12.5pt; margin: 14pt 0 4pt; page-break-after: avoid; }}
  p, li {{ margin: 4pt 0; }}
  img {{ max-width: 100%; height: auto; max-height: 105mm; display: block;
         margin: 6pt auto; page-break-inside: avoid; }}
  img[alt="Arquitectura implementada"] {{ max-height: 165mm; }}
  table {{ border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 4pt 6pt; vertical-align: top; }}
  th {{ background: #f1f5f9; text-align: left; }}
  code {{ background: #f1f5f9; padding: 1pt 3pt; border-radius: 3pt; font-size: 9pt; }}
  pre {{ background: #f1f5f9; padding: 6pt; white-space: pre-wrap; }}
  blockquote {{ border-left: 3px solid #64748b; margin: 6pt 0; padding-left: 8pt; color: #475569; }}
  .meta {{ color: #475569; font-size: 9.5pt; margin-bottom: 12pt; }}
</style></head><body>{body}</body></html>"""


class GuideError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _embed_images(html: str, guide_dir: Path) -> tuple[str, int]:
    count = 0
    missing: list[str] = []

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        src = match.group(2)
        if src.startswith(("http://", "https://", "data:")):
            return match.group(0)
        path = (guide_dir / src).resolve()
        if not path.is_file():
            missing.append(src)
            return match.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        count += 1
        return f"{match.group(1)}data:{mime};base64,{encoded}{match.group(3)}"

    rendered = IMAGE_RE.sub(replace, html)
    if missing:
        raise GuideError("image_missing", f"Faltan imágenes: {', '.join(missing)}")
    return rendered, count


def _preflight(html: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            failed = page.evaluate(
                "() => Array.from(document.images)"
                ".filter(img => !(img.complete && img.naturalWidth > 0)).length"
            )
            if failed:
                raise GuideError(
                    "image_not_loaded",
                    f"Chrome no cargó {failed} imagen(es) de la guía.",
                )
        finally:
            browser.close()


def render_guide(guide: Path, output: Path) -> dict[str, object]:
    text = guide.read_text(encoding="utf-8")
    markdown = MarkdownIt("default", {"html": True, "linkify": False})
    body = markdown.render(text)
    body, images = _embed_images(body, guide.parent)
    html = TEMPLATE.format(body=body)
    _preflight(html)
    settings = get_settings()
    data = render_pdf(settings, html, output)
    return {
        "output": str(output),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "images": images,
        "guide_sha256": hashlib.sha256(guide.read_bytes()).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--guide",
        type=Path,
        default=Path("docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.pdf"),
    )
    args = parser.parse_args()
    try:
        result = render_guide(args.guide, args.output)
    except GuideError as exc:
        print(f"{exc.code}: {exc.message}")
        return (exc.code == "image_missing" and 2) or 2
    except Exception as exc:  # pragma: no cover - browser/runtime gate
        print(f"guide_render_failed: {exc}")
        return 3
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
