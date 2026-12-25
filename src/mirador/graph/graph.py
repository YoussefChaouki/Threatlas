"""LangGraph pipeline construction and execution entry point."""

import time
from typing import Any, cast
from uuid import uuid4

import structlog
from langchain_core.messages import HumanMessage

from mirador.agents.analyst import AnalystAgent
from mirador.agents.critic import CriticAgent
from mirador.agents.planner import PlannerAgent
from mirador.agents.researcher import ResearcherAgent
from mirador.agents.writer import WriterAgent
from mirador.exceptions import AgentError
from mirador.graph.edges import route_after_critic
from mirador.graph.state import AgentState
from mirador.memory.embeddings import get_openai_embed_fn
from mirador.memory.episodic import EpisodicMemory
from mirador.memory.semantic import SemanticMemory
from mirador.schemas.models import ThreatReport

logger = structlog.get_logger(__name__)


def build_graph(
    checkpointer: Any = None,  # noqa: ANN401
    pg_pool: Any = None,  # noqa: ANN401
    *,
    use_episodic: bool = True,
) -> Any:  # noqa: ANN401
    """Compile and return the Mirador StateGraph.

    Args:
        checkpointer: Optional LangGraph checkpointer (e.g. AsyncRedisSaver).
            Justified Any: CompiledStateGraph has no stable public import across
            LangGraph minor versions.
        pg_pool: Optional asyncpg pool. When provided, Planner (episodic
            lookup), Analyst (threat pattern lookup) and Writer (summary
            persistence) are wired up against it; otherwise they fall back
            to no-op behaviour and no ``ThreatReportSummary`` is written.
        use_episodic: Set to ``False`` to neither read nor write past runs,
            so that repeated evaluation runs stay independent.

    Returns:
        Compiled StateGraph ready for ainvoke.
    """
    from langgraph.graph import END, StateGraph

    episodic = EpisodicMemory(pool=pg_pool) if pg_pool is not None and use_episodic else None
    semantic = SemanticMemory(pool=pg_pool) if pg_pool is not None else None
    embed_fn = get_openai_embed_fn() if pg_pool is not None else None

    planner = PlannerAgent(episodic_memory=episodic, embed_fn=embed_fn)
    researcher = ResearcherAgent()
    analyst = AnalystAgent(semantic_memory=semantic, embed_fn=embed_fn)
    critic = CriticAgent()
    writer = WriterAgent(episodic_memory=episodic, embed_fn=embed_fn)

    graph: StateGraph = StateGraph(AgentState)  # type: ignore[type-arg]
    graph.add_node("planner", planner.run)
    graph.add_node("researcher", researcher.run)
    graph.add_node("analyst", analyst.run)
    graph.add_node("critic", critic.run)
    graph.add_node("writer", writer.run)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "researcher")
    graph.add_edge("researcher", "analyst")
    graph.add_edge("analyst", "critic")
    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {"researcher": "researcher", "writer": "writer"},
    )
    graph.add_edge("writer", END)

    return graph.compile(checkpointer=checkpointer)


async def run_pipeline(
    target_description: str,
    session_id: str | None = None,
    checkpointer: Any = None,  # noqa: ANN401
    pg_pool: Any = None,  # noqa: ANN401
    *,
    use_episodic: bool = True,
) -> ThreatReport:
    """Execute the full Mirador pipeline and return a ThreatReport.

    Args:
        target_description: AI system architecture description to analyse.
        session_id: Optional session ID; a UUID is generated when omitted.
        checkpointer: Optional LangGraph checkpointer for working memory.
        pg_pool: Optional asyncpg pool, see :func:`build_graph`.
        use_episodic: See :func:`build_graph`.

    Returns:
        Completed ThreatReport.

    Raises:
        AgentError: If the pipeline completes without generating a report.
    """
    resolved_id = session_id or str(uuid4())
    compiled = build_graph(checkpointer, pg_pool=pg_pool, use_episodic=use_episodic)

    initial_state: AgentState = {
        "messages": [HumanMessage(content=target_description)],
        "target_description": target_description,
        "session_id": resolved_id,
        "plan": [],
        "findings": [],
        "threat_surfaces": [],
        "critic_report": None,
        "threat_report": None,
        "iteration_count": 0,
        "should_continue": True,
        "session_start_time": time.time(),
    }
    config = {"configurable": {"thread_id": resolved_id}}

    logger.info("pipeline_start", session_id=resolved_id, target=target_description[:80])
    result: AgentState = cast(AgentState, await compiled.ainvoke(initial_state, config))

    report = result["threat_report"]
    if report is None:
        raise AgentError(f"Pipeline completed without a ThreatReport for session {resolved_id}")
    return report
