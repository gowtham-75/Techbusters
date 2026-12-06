"""Composition root: builds every dependency from Settings exactly once per app instance."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import Engine

from app.agents.action_planning import ActionPlanningAgent
from app.agents.conversation import ConversationAgent
from app.agents.guardrails import GuardrailsAgent
from app.agents.language import LanguageAgent
from app.agents.message_understanding import MessageUnderstandingAgent
from app.agents.reminder import ReminderAgent
from app.agents.reply_generation import ReplyGenerationAgent
from app.agents.url_safety import UrlSafetyAgent
from app.core.clock import Clock, DemoClock, SystemClock
from app.core.config import Settings
from app.core.logging import get_logger
from app.db.session import create_db_engine, create_session_factory, init_db
from app.graph.orchestrator import AgentSet, SandeshGraph
from app.providers.llm.base import LLMProvider
from app.providers.llm.factory import build_llm_provider
from app.providers.url_reputation.base import MockUrlReputationProvider, UrlReputationProvider
from app.repositories import Repositories
from app.seed.seeder import seed_database
from app.services.approvals import ApprovalService
from app.services.events import EventRecorder
from app.services.url_safety import UrlSafetyService
from app.tools.builtin import ToolDeps, build_tool_registry
from app.tools.registry import ToolRegistry

logger = get_logger(__name__)


@dataclass
class Container:
    settings: Settings
    engine: Engine
    repos: Repositories
    events: EventRecorder
    approvals: ApprovalService
    llm: LLMProvider
    url_service: UrlSafetyService
    registry: ToolRegistry
    agents: AgentSet
    graph: SandeshGraph
    demo_clock: Clock
    system_clock: Clock
    checkpointer: Any
    providers: dict[str, Any]

    def close(self) -> None:
        self.url_service.close()
        conn = getattr(self.checkpointer, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
        self.engine.dispose()


def build_url_provider(settings: Settings, clock: Clock) -> UrlReputationProvider:
    if settings.url_reputation_provider == "google_web_risk":
        if settings.web_risk_enabled:
            from app.providers.url_reputation.web_risk import GoogleWebRiskProvider

            return GoogleWebRiskProvider(
                api_key=settings.google_web_risk_api_key.get_secret_value(),  # type: ignore[union-attr]
                timeout_seconds=settings.url_reputation_timeout_seconds,
                clock=clock,
            )
        logger.warning("URL_REPUTATION_PROVIDER=google_web_risk but GOOGLE_WEB_RISK_API_KEY is missing; using the mock provider")
    return MockUrlReputationProvider(clock)


def build_checkpointer(settings: Settings) -> Any:
    if settings.checkpoint_backend == "sqlite":
        from langgraph.checkpoint.sqlite import SqliteSaver

        path = Path(settings.checkpoint_sqlite_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), check_same_thread=False)
        saver = SqliteSaver(conn)
        saver.setup()
        return saver
    return InMemorySaver()


def build_container(settings: Settings, *, demo_clock: Clock | None = None, system_clock: Clock | None = None,
                    llm: LLMProvider | None = None, url_provider: UrlReputationProvider | None = None) -> Container:
    engine = create_db_engine(settings.database_url)
    init_db(engine)
    session_factory = create_session_factory(engine)
    counts = seed_database(session_factory)
    logger.info("Database ready", extra={"seeded": counts})

    repos = Repositories(session_factory)
    demo_clock = demo_clock or DemoClock(settings.demo_now)
    system_clock = system_clock or SystemClock()
    events = EventRecorder(repos)
    approvals = ApprovalService(repos, system_clock, settings.approval_ttl_seconds)
    llm = llm or build_llm_provider(settings)
    url_provider = url_provider or build_url_provider(settings, system_clock)
    url_service = UrlSafetyService(url_provider, system_clock, settings.url_reputation_timeout_seconds,
                                   settings.url_reputation_cache_ttl_seconds)
    registry = build_tool_registry(ToolDeps(repos, llm, url_service, demo_clock, settings.llm_timeout_seconds),
                                   events, approvals, settings.tool_timeout_seconds)

    guardrails = GuardrailsAgent(registry, events)
    planner = ActionPlanningAgent(registry, events)
    agents = AgentSet(
        guardrails=guardrails,
        understanding=MessageUnderstandingAgent(registry, events, demo_clock),
        language=LanguageAgent(registry, events, guardrails),
        planner=planner,
        reply=ReplyGenerationAgent(registry, events, guardrails),
        reminder=ReminderAgent(registry, events, demo_clock),
        url=UrlSafetyAgent(registry, events, repos),
        conversation=ConversationAgent(registry, events, planner),
    )
    providers = {
        "llm": {"name": getattr(llm, "name", "unknown"), "mock": bool(getattr(llm, "mock", True)),
                "model": getattr(llm, "model", None)},
        "url_reputation": {"name": getattr(url_provider, "name", "unknown"), "mock": bool(getattr(url_provider, "mock", True))},
        "checkpointer": settings.checkpoint_backend,
        "delivery": {"name": "local-outbox", "mock": True},
    }
    checkpointer = build_checkpointer(settings)
    graph = SandeshGraph(repos=repos, events=events, approvals=approvals, registry=registry, agents=agents,
                         checkpointer=checkpointer, providers=providers)
    return Container(settings=settings, engine=engine, repos=repos, events=events, approvals=approvals, llm=llm,
                     url_service=url_service, registry=registry, agents=agents, graph=graph, demo_clock=demo_clock,
                     system_clock=system_clock, checkpointer=checkpointer, providers=providers)
