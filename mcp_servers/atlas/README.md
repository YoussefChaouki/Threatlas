# threatlas-mcp-atlas

MITRE ATLAS MCP server. Exposes 3 stdio tools backed by a bundled ATLAS release
and an in-memory cosine-similarity index over OpenAI
`text-embedding-3-small` vectors.

## Tools

- `search_techniques(query, max_results=10)` — semantic search over technique
  name + description + tactic.
- `get_technique_detail(technique_id)` — exact lookup by ATLAS id (e.g.
  `AML.T0051`).
- `search_by_tactic(tactic_name)` — case-insensitive filter by ATLAS
  tactic name.

## Setup

The ATLAS 2026.11 release (format v6) is bundled in `data/`, under its own
Apache 2.0 license, so there is nothing to download. To use another release, get
a `dist/v6/ATLAS-<version>.yaml` file from
[mitre-atlas/atlas-data](https://github.com/mitre-atlas/atlas-data) and point
`ATLAS_DATA_PATH` at it.

`OPENAI_API_KEY` must be set: the embedding index is built on the
first search. Tests inject a deterministic embed function and never hit the
OpenAI API.

## Run

```bash
python mcp_servers/atlas/server.py
```
