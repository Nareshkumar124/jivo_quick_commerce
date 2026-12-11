"""core.W002 / core.W003 (`check --deploy`, audit 2026-12-10): weak DB TLS mode and no
connection reuse are warnings in production, never errors."""

import copy

import pytest
from django.core.checks import WARNING

from apps.core.checks import check_database_connection


@pytest.fixture
def production(settings, monkeypatch):
    settings.APP_ENVIRONMENT = "production"
    settings.ALLOWED_HOSTS = ["jqc.jivo.in"]
    db = copy.deepcopy(settings.DATABASES["default"])  # never the live connection's dict
    monkeypatch.setattr("apps.core.checks._default_db", lambda: db)
    db["OPTIONS"]["sslmode"] = "require"
    db["OPTIONS"].pop("pool", None)
    db["CONN_MAX_AGE"] = 60
    return db


def ids(messages):
    return sorted(m.id for m in messages)


def test_clean_production_has_no_warning(production):
    assert check_database_connection(None) == []
    production["CONN_MAX_AGE"] = 0
    production["OPTIONS"]["pool"] = {"min_size": 2}
    assert check_database_connection(None) == []


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer", None])
def test_weak_sslmode_warns(production, mode):
    production["OPTIONS"]["sslmode"] = mode
    messages = check_database_connection(None)
    assert ids(messages) == ["core.W002"]
    assert all(m.level == WARNING for m in messages)


def test_no_connection_reuse_warns(production):
    production["CONN_MAX_AGE"] = 0
    messages = check_database_connection(None)
    assert ids(messages) == ["core.W003"]
    assert messages[0].level == WARNING


def test_not_production_or_ci_dry_run(production, settings):
    production["OPTIONS"]["sslmode"] = "disable"
    production["CONN_MAX_AGE"] = 0
    settings.ALLOWED_HOSTS = ["api.example.com"]  # CI's dry run
    assert check_database_connection(None) == []
    settings.ALLOWED_HOSTS = ["jqc.jivo.in"]
    settings.APP_ENVIRONMENT = "staging"
    assert check_database_connection(None) == []
