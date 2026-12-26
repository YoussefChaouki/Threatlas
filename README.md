# Mirador — Multi-agent AI Vulnerability Intelligence

[![CI](https://github.com/YoussefChaouki/mirador-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/YoussefChaouki/mirador-ai/actions/workflows/ci.yml)
![Coverage](https://img.shields.io/badge/coverage-92%25-brightgreen)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-1c3c3c)
![License: MIT](https://img.shields.io/badge/license-MIT-yellow)

*Formerly Threatlas, originally NEXUS. Not affiliated with ThreatModeler or ThreatModeler Nexus.*

Describe an AI deployment in plain English — Mirador returns a structured
**ThreatReport**: attack surfaces with calibrated severity, CVE references,
arXiv papers, MITRE ATLAS techniques, OWASP LLM Top 10 mapping, and
mitigations. Five specialized agents research, synthesize, and *criticize*
the analysis in a feedback loop until coverage crosses an objective,
deterministically-computed threshold.

---

## Why multi-agent?

A single "you are a security expert" prompt produces plausible-sounding but
shallow threat models: no evidence, flat severity, and whatever OWASP
categories the model happens to remember. Mirador splits the job across five
LangGraph nodes sharing one typed `AgentState`, with a bounded feedback loop
between Critic and Researcher:

```mermaid
flowchart TD
    T["target_description"] --> P["Planner<br/>4-6 ResearchTask, grounded in<br/>similar past runs (episodic memory)"]
    P --> R["Researcher<br/>fans out to MCP servers"]
    R --> A["Analyst<br/>synthesizes ThreatSurfaces,<br/>rubric-calibrated severity"]
    A --> C{"Critic<br/>OWASP coverage ≥ 0.6?"}
    C -- "no · iteration < 3<br/>re_research_tasks for the gaps" --> R
    C -- "yes · or max_iterations hit" --> W["Writer<br/>assembles ThreatReport"]
    W --> TR(["ThreatReport"])
```

Every finding cites a real identifier (`CVE-…`, `arxiv:…`, `AML.T…`) fetched
at analysis time — the LLM never invents evidence. The Critic recomputes its
coverage score deterministically from the surfaces' OWASP categories, so the
feedback loop is driven by arithmetic, not by a model grading its own homework.

See [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) for a real run traced
node-by-node, including a re-research pass triggered by a low coverage score.

### Evidence sources and memory

```mermaid
flowchart LR
    subgraph mcp["MCP servers (stdio subprocesses)"]
        ARX["arXiv<br/>search_papers"]
        NVD["NVD<br/>search_cves"]
        ATL["MITRE ATLAS<br/>search_techniques"]
        CA["Code Analysis*<br/>analyze_dependencies<br/>detect_patterns<br/>extract_attack_surface"]
    end
    subgraph memory["Memory"]
        WM[("Redis<br/>working / checkpointer")]
        EP[("pgvector<br/>episodic: past ThreatReportSummary")]
        SM[("pgvector<br/>semantic: ATLAS/OWASP patterns<br/>(read-only)")]
    end
    Researcher --> ARX
    Researcher --> NVD
    Researcher --> ATL
    Planner -. "similarity search" .-> EP
    Analyst -. "pattern lookup" .-> SM
    Writer -. "persists summary" .-> EP
```

\* `Code Analysis` is registered and independently testable but not yet wired
into the Researcher's automatic fan-out — call it directly via its MCP tools
for now. MITRE ATLAS runs on the bundled 2026.11 release (Apache 2.0).

## Evaluation — what is and isn't proven

Measured on 2026-12-24 with live `gpt-6-luna`: 5 target architectures, 3 runs
each, against a single prompt that receives the same OWASP 2026 list
([full results and method](docs/EVAL_RESULTS.md)).

| | Mirador | Single prompt |
|--|--|--|
| Expected OWASP categories found | 73% | 96% |
| Expected threats found, automatic name matching | 69% | 56% |
| Expected threats found, checked by hand | 84% | 76–96% |
| Evidence citations (CVE / arXiv / ATLAS ids) | every surface | none |
| Time per analysis | about 4 min | about 2 s |

**On this benchmark, Mirador does not find more threats than a single good
prompt.** The benchmark only asks for three well-known threats per target, and
it does not penalise a prompt that lists all ten categories. What Mirador adds
is what the benchmark does not score: each surface comes with sourced evidence,
a severity justified against the target's trust boundaries, and mitigations.
Whether that evidence is relevant enough to be useful still has to be measured.

Severity calibration is validated in both directions on real runs: a public
no-auth RAG service yields critical/high surfaces, while a locked-down
internal service (SSO, private VPC, trusted users) yields medium-only — the
distribution tracks the target's actual trust boundaries instead of
defaulting to HIGH.

## Architecture

- **Agents** (`src/mirador/agents/`) — five async LangGraph nodes sharing a
  typed `AgentState`; state is never mutated, every node returns a new dict.
  The Critic→Researcher feedback loop is bounded by `max_iterations=3` and
  stops early when coverage no longer improves.
- **Memory** (`src/mirador/memory/`) — three layers: Redis checkpointing
  (working), pgvector episodic store of past report summaries (the Planner
  retrieves similar architectures), and a read-only pgvector semantic library
  of ATLAS/OWASP patterns ingested by `scripts/ingest_patterns.py`.
- **MCP servers** (`mcp_servers/`) — four standalone stdio processes (arXiv,
  NVD, MITRE ATLAS, Code Analysis) speaking the Model Context Protocol, each
  with its own `pyproject.toml`, rate limiting/retries where relevant, and
  typed Pydantic envelopes. The Researcher fans out to the first three;
  Code Analysis is available but not yet in that automatic loop.
- **Observability** — every LLM call carries a Langfuse callback with a
  shared metadata vocabulary (`agent`, `iteration`, `step`, `session_id`);
  structured logs (`structlog`) expose per-pass coverage breakdowns.
- **API + frontend** — FastAPI with SSE streaming (`/analyze/stream`) feeding
  a Next.js 16 terminal-style UI: live agent pipeline rail, severity
  spectrum, critic coverage gauge.

## Quick start

```bash
git clone https://github.com/YoussefChaouki/mirador-ai.git && cd mirador-ai
cp .env.example .env          # set OPENAI_API_KEY (Langfuse keys optional)
docker compose --profile setup run --rm init   # one-off: embed the ATLAS/OWASP pattern library
docker compose up -d          # postgres (pgvector) + redis + api on :8000

curl -X POST localhost:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"target_description": "FastAPI + pgvector RAG, OpenAI API, no auth, user uploads, public internet"}'
```

For the UI: `cd frontend && npm install && npm run dev` → http://localhost:3000.

Local development: `uv sync --extra dev` installs the locked versions, then
`uv run make dev` (API with reload) and `uv run make ci` (ruff, mypy --strict,
pytest with a mocked LLM, and each MCP server's own tests). CI also builds the
Docker image, boots the four MCP servers inside it and checks `/health`.

## Deployment

[`infra/`](infra/README.md) describes the Azure deployment in Terraform: Container
Apps, managed PostgreSQL, Microsoft Foundry models and Microsoft sign-in, with
managed identities instead of API keys. It is validated in CI and has not been
applied to a subscription yet.

## Project structure

```
src/mirador/
├── agents/          planner · researcher · analyst · critic · writer
├── graph/           LangGraph StateGraph, routing, SSE streaming
├── memory/          working (Redis) · episodic & semantic (pgvector)
├── mcp/             stdio client + tool registry
├── observability/   Langfuse handler factory
├── schemas/         Pydantic models — single source of truth
└── api/             FastAPI app
mcp_servers/         arxiv/ · nvd/ · atlas/ · code_analysis/   (standalone MCP processes)
frontend/            Next.js 16 terminal UI
tests/eval/          benchmark harness + baseline comparison
infra/               Azure infrastructure (Terraform)
docs/adr/            architecture decision records
```

## Design decisions

Key choices are documented as ADRs in [`docs/adr/`](docs/adr/), notably:
[severity calibration rubric](docs/adr/0007-severity-calibration.md),
[two-stage relevance filtering](docs/adr/0008-relevance-filtering.md), and
[deterministic critic scoring + target grounding](docs/adr/0009-deterministic-critic-and-target-grounding.md).

## What's next

Mirador is the research stage of a three-project AI-security arc:

1. **Mirador** *(this repo)* — threat intelligence: what can go wrong, with evidence.
2. **ThreatRAG** — knowledge graph linking surfaces, techniques and mitigations across reports.
3. **RedTeamForge** — execution: turning surfaces into reproducible red-team scenarios.

## License

[MIT](LICENSE)
