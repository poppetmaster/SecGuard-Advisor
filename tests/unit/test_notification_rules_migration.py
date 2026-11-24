"""Notification rule migration is additive and reversible."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from secguard_advisor.config import get_settings


def test_notification_rules_migration_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SECGUARD_STORAGE_DIR", str(tmp_path / "storage"))
    get_settings.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    database = tmp_path / "storage" / "secguard.sqlite3"
    engine = create_engine(f"sqlite:///{database}")
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "notification_rules",
        "notification_rule_contacts",
        "notification_rule_evaluations",
        "notification_events",
        "notification_components",
        "notification_attempts",
    } <= tables

    rule_columns = {column["name"] for column in inspector.get_columns("notification_rules")}
    assert {
        "case_id",
        "version",
        "status",
        "trigger_type",
        "conditions_json",
        "content_policy_json",
        "synthesis_policy",
        "author_declared",
        "content_sha256",
        "supersedes_rule_id",
    } <= rule_columns
    evaluation_columns = {
        column["name"] for column in inspector.get_columns("notification_rule_evaluations")
    }
    assert {
        "case_id",
        "import_id",
        "rule_id",
        "generation_key",
        "report_version_id",
        "status",
        "reason_code",
        "error_code",
        "recovery_attempts",
    } <= evaluation_columns

    evaluation_uniques = {
        tuple(sorted(constraint["column_names"]))
        for constraint in inspector.get_unique_constraints("notification_rule_evaluations")
    }
    assert ("generation_key",) in evaluation_uniques
    assert ("import_id", "rule_id") in evaluation_uniques
    rule_uniques = {
        tuple(sorted(constraint["column_names"]))
        for constraint in inspector.get_unique_constraints("notification_rules")
    }
    assert ("case_id", "version") in rule_uniques
    engine.dispose()

    command.downgrade(config, "b8c9d0e1f2a3")
    engine = create_engine(f"sqlite:///{database}")
    tables = set(inspect(engine).get_table_names())
    assert "notification_rules" in tables
    assert "notification_rule_evaluations" in tables
    columns = {
        column["name"] for column in inspect(engine).get_columns("notification_rule_evaluations")
    }
    assert "recovery_attempts" not in columns
    assert "notification_events" in tables
    engine.dispose()
    get_settings.cache_clear()
