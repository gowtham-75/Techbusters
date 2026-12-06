"""Shared fixtures: isolated temp database, in-memory checkpoints, deterministic clocks, mock providers."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.container import Container, build_container

DEMO_NOW = datetime.fromisoformat("2025-12-11T10:48:00+05:30")


class FakeClock:
    """Mutable clock for approval-expiry tests."""

    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2025, 12, 11, 5, 18, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self.current

    def advance(self, seconds: float) -> None:
        self.current += timedelta(seconds=seconds)


def make_settings(tmp_path: Path, **overrides) -> Settings:
    values = dict(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        checkpoint_backend="memory",
        llm_provider="mock",
        url_reputation_provider="mock",
        environment="test",
        log_level="WARNING",
        rate_limit_per_minute=10_000,
        demo_now=DEMO_NOW,
        approval_ttl_seconds=600,
        static_dir=str(tmp_path / "no-frontend"),
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def container(tmp_path: Path, clock: FakeClock) -> Iterator[Container]:
    c = build_container(make_settings(tmp_path), system_clock=clock)
    yield c
    c.close()


@pytest.fixture
def client(tmp_path: Path, container: Container) -> Iterator[TestClient]:
    app = create_app(container.settings, container=container)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def graph(container: Container):
    return container.graph


def new_thread(container: Container, message_id: str, language: str = "en") -> str:
    return container.repos.conversations.create(message_id, language).thread_id
