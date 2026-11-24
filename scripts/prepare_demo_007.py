"""Prepare the 007 demonstration instance (demo-007, instance demo007)."""

from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy.exc import OperationalError

from secguard_advisor.config import get_settings
from secguard_advisor.db.engine import create_engine_for_settings, create_session_factory
from secguard_advisor.documents.embedding import OllamaEmbeddingClient
from secguard_advisor.retrieval.index import QdrantIndex
from secguard_advisor.retrieval.instance import (
    InstanceConfigurationError,
    InstanceLockBusy,
    lock_conflict_code,
)
from secguard_advisor.seed.demo_007 import (
    DemoRootError,
    init_marker,
    prepare_demo_007,
    status_snapshot,
    validate_root,
)


def _print(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _root_payload(info) -> dict:
    return {
        "root": str(info.root),
        "instance_id": info.instance_id,
        "state": info.state,
        "marked": info.marked,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--validate", action="store_true", help="validate root and identity (read-only)"
    )
    group.add_argument("--init-marker", action="store_true", help="validate and write the marker")
    group.add_argument("--status", action="store_true", help="show read-only instance status")
    args = parser.parse_args(argv)
    settings = get_settings()
    try:
        if args.validate:
            _print(_root_payload(validate_root(settings)))
            return 0
        if args.init_marker:
            info = init_marker(settings)
            _print(_root_payload(info))
            return 0
        if args.status:
            _print(status_snapshot(settings))
            return 0
        info = validate_root(settings)
        if not info.marked:
            print("marker_missing: ejecutá --init-marker antes de preparar.", file=sys.stderr)
            return 4
        manifest = settings.corpus_dir / "manifest.json"
        originals = settings.corpus_dir / "originals"
        if not manifest.exists() or not originals.exists():
            print(
                "faltan el manifiesto o los originales del corpus; ejecutá `make corpus` una vez.",
                file=sys.stderr,
            )
            return 2
        engine = create_engine_for_settings(settings)
        factory = create_session_factory(engine)
        embedder = OllamaEmbeddingClient(
            base_url=settings.ollama_base_url,
            model=settings.ollama_embedding_model,
            dimension=settings.embedding_dim,
            context_tokens=settings.embedding_context_tokens,
        )
        index = QdrantIndex(
            url=settings.qdrant_url,
            instance_id=settings.instance_id,
            timeout=settings.qdrant_timeout_seconds,
        )
        try:
            report = prepare_demo_007(factory, settings, embedder, index)
        except (InstanceConfigurationError, OperationalError) as exc:
            print(f"no se pudo preparar la demo: {exc}", file=sys.stderr)
            return 2
        except InstanceLockBusy as exc:
            print(f"{lock_conflict_code(exc.owner)}: lock de instancia ocupado.", file=sys.stderr)
            return 3
        finally:
            embedder.close()
            index.close()
            engine.dispose()
        failed = [item for item in report.corpus if item.status == "failed"]
        _print(
            {
                "instance_id": info.instance_id,
                "root": str(info.root),
                "case_id": report.case_id,
                "contact_id": report.contact_id,
                "documents": report.documents,
                "chunks": report.chunks,
                "corpus": [(item.status, item.chunks) for item in report.corpus],
                "failed_sources": len(failed),
            }
        )
        return 1 if failed else 0
    except DemoRootError as exc:
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
