# =============================================================================
# SecGuard Advisor — automatización de tareas
# =============================================================================

SHELL := /bin/bash

.DEFAULT_GOAL := help
.PHONY: help install assets dev demo demo-prepare demo-007 demo-007-prepare demo-007-status guide-pdf corpus seed-demo qdrant-up qdrant-down qdrant-health qdrant-rebuild import-evaluation lint format format-check test test-integration test-external check clean

help: ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Sincroniza el entorno e instala hooks y recursos
	uv sync --locked
	uv run pre-commit install
	npm ci

assets: ## Compila Tailwind y copia los recursos vendorizados
	npm run build

dev: ## Servidor local en 127.0.0.1 con un worker
	@if [ ! -f src/secguard_advisor/web/app.py ]; then echo "no implementado: la aplicación llega en T019"; exit 1; fi
	uv run uvicorn --factory secguard_advisor.web.app:create_app --host 127.0.0.1 --port 8000 --workers 1 --reload

DEMO_STORAGE := $(CURDIR)/storage/demo

demo-prepare: ## Prepara storage/demo: migraciones, corpus público y dataset sintético
	@mkdir -p "$(DEMO_STORAGE)"
	@if [ ! -f data/corpus/manifest.json ]; then echo "faltan el manifiesto o los originales del corpus; ejecutá make corpus una vez"; exit 2; fi
	SECGUARD_STORAGE_DIR="$(DEMO_STORAGE)" uv run alembic upgrade head
	SECGUARD_STORAGE_DIR="$(DEMO_STORAGE)" uv run python scripts/prepare_demo.py

demo: demo-prepare ## Prepara y arranca la demostración sobre storage/demo
	SECGUARD_STORAGE_DIR="$(DEMO_STORAGE)" uv run uvicorn --factory secguard_advisor.web.app:create_app --host 127.0.0.1 --port 8000 --workers 1

DEMO_007_STORAGE := $(CURDIR)/demo-007
DEMO_007_ENV = SECGUARD_STORAGE_DIR="$(DEMO_007_STORAGE)" SECGUARD_INSTANCE_ID=demo007 SECGUARD_TELEGRAM_TRANSPORT=stub SECGUARD_GENERATION_PROVIDER=ollama SECGUARD_GENERATION_MODEL=qwen3.5:9b

demo-007-prepare: ## Prepara demo-007: validación, marcador, migraciones, corpus y datos
	@if [ ! -f data/corpus/manifest.json ]; then echo "faltan el manifiesto o los originales del corpus; ejecutá make corpus una vez"; exit 2; fi
	$(DEMO_007_ENV) uv run python scripts/prepare_demo_007.py --validate
	$(DEMO_007_ENV) uv run python scripts/prepare_demo_007.py --init-marker
	$(DEMO_007_ENV) uv run alembic upgrade head
	$(DEMO_007_ENV) uv run python scripts/prepare_demo_007.py

demo-007: demo-007-prepare ## Prepara y arranca la demo 007 en 127.0.0.1:8001
	$(DEMO_007_ENV) uv run uvicorn --factory secguard_advisor.web.app:create_app --host 127.0.0.1 --port 8001 --workers 1

demo-007-status: ## Muestra el estado de demo-007 sin modificarlo
	$(DEMO_007_ENV) uv run python scripts/prepare_demo_007.py --status

guide-pdf: ## Exporta la guía de estudio y demo a PDF local
	uv run python scripts/render_guide.py

corpus: ## Descarga y verifica el corpus oficial
	uv run python scripts/fetch_corpus.py

corpus-ingest: ## Ingesta el corpus verificado en SQLite y Chroma
	uv run python scripts/ingest_corpus.py

seed-demo: ## Carga los datos sintéticos de demostración
	uv run python scripts/seed_demo.py

qdrant-up: ## Levanta el servidor Qdrant local con el compose fijado
	docker compose -f compose.qdrant.yml up -d

qdrant-down: ## Detiene el servidor Qdrant conservando el volumen
	docker compose -f compose.qdrant.yml down

qdrant-health: ## Comprueba /readyz y muestra la versión del servidor Qdrant
	@curl -fsS http://127.0.0.1:6333/readyz
	@curl -fsS http://127.0.0.1:6333/

qdrant-rebuild: ## Reconstruye el índice documental en Qdrant desde SQLite
	uv run python scripts/rebuild_qdrant.py

import-evaluation: ## Importa el informe congelado de evaluación 005 (idempotente)
	uv run python scripts/import_evaluation_005.py

lint: ## Ejecuta Ruff (lint)
	uv run ruff check .

format: ## Formatea el código con Ruff
	uv run ruff format .

format-check: ## Verifica el formato sin modificarlo
	uv run ruff format --check .

test: ## Ejecuta las pruebas rápidas (sin integración ni externas)
	uv run pytest -m "not integration and not external"

test-integration: ## Ejecuta las pruebas de integración reales
	uv run pytest -m integration

test-external: ## Ejecuta solo las pruebas externas autorizadas (sin claves se omiten)
	uv run pytest -m external

check: lint format-check test ## Verificación completa (lint + formato + pruebas)

clean: ## Limpia cachés y artefactos locales
	rm -rf .pytest_cache .ruff_cache .mypy_cache dist build htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
