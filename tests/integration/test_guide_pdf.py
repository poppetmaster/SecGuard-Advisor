"""Integration test for the 007 guide PDF export."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import render_guide as guide_module  # noqa: E402

pytestmark = pytest.mark.integration
GUIDE = REPO / "docs/presentacion/Guia_Estudio_y_Demo_SecGuard_Advisor.md"


def test_guide_pdf_has_content_images_and_diagram(tmp_path: Path) -> None:
    output = tmp_path / "guia.pdf"
    result = guide_module.render_guide(GUIDE, output)
    assert output.is_file()
    assert result["images"] == 10
    assert len(str(result["sha256"])) == 64
    assert result["guide_sha256"] == guide_module.hashlib.sha256(GUIDE.read_bytes()).hexdigest()
    reader = PdfReader(str(output))
    assert len(reader.pages) > 0
    text = " ".join(" ".join((page.extract_text() or "").split()) for page in reader.pages)
    assert "Arquitectura implementada" in text
    assert "Correspondencia con la rúbrica" in text
    assert "60 segundos" in text
    assert sum(len(page.images) for page in reader.pages) >= 10


def test_guide_pdf_rejects_missing_image(tmp_path: Path) -> None:
    broken = tmp_path / "guia.md"
    broken.write_text(
        GUIDE.read_text(encoding="utf-8").replace(
            "imagenes/14-arquitectura.png", "imagenes/no-existe.png"
        ),
        encoding="utf-8",
    )
    with pytest.raises(guide_module.GuideError) as error:
        guide_module.render_guide(broken, tmp_path / "guia.pdf")
    assert error.value.code == "image_missing"
