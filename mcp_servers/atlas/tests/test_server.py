"""Tests for the MITRE ATLAS MCP server.

Tools run on a hand-built minimal v6 document plus a deterministic embed
function, so nothing calls OpenAI. One test loads the bundled release.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from atlas_loader import AtlasLoadError, load_atlas_techniques, parse_atlas_document
from schemas import ATLASTechnique, MCPToolError
from server import get_technique_detail, search_by_tactic, search_techniques, set_search
from vector_search import ATLASVectorSearch

# --- Fixtures -------------------------------------------------------------


def _document() -> dict[str, Any]:
    """Minimal ATLAS v6 document: 4 techniques, 1 mitigation, 1 case study."""

    def link(source: str, kind: str, target: str) -> dict[str, str]:
        return {"source": source, "target": target, "relationship-type": kind}

    return {
        "format-version": "6.2.0",
        "tactics": {
            "AML.TA0001": {"name": "AI Attack Staging"},
            "AML.TA0002": {"name": "Reconnaissance"},
        },
        "techniques": {
            "AML.T0051": {
                "name": "Prompt Injection",
                "description": "Adversaries may craft inputs that override system instructions.",
            },
            "AML.T0051.000": {
                "name": "Direct",
                "description": "The adversary types the payload as a user of the LLM.",
            },
            "AML.T0014": {
                "name": "Discover ML Model Family",
                "description": "Adversaries may identify the family of a deployed model.",
            },
            "AML.T0015": {
                "name": "Evade ML Model",
                "description": "Adversaries craft inputs to bypass an ML classifier.",
            },
        },
        "mitigations": {"AML.M0001": {"name": "Input validation"}},
        "case-studies": {"AML.CS0001": {"name": "Bing Chat jailbreak (2023)"}},
        "relationships": {
            "AML.T0051": {"achieves": [link("AML.T0051", "achieves", "AML.TA0001")]},
            "AML.T0051.000": {
                "specializes": [link("AML.T0051.000", "specializes", "AML.T0051")],
            },
            "AML.T0014": {"achieves": [link("AML.T0014", "achieves", "AML.TA0002")]},
            "AML.T0015": {"achieves": [link("AML.T0015", "achieves", "AML.TA0001")]},
            "AML.M0001": {"mitigates": [link("AML.M0001", "mitigates", "AML.T0051")]},
            "AML.CS0001": {"employs": [link("AML.CS0001", "employs", "AML.T0051")]},
        },
    }


def _fake_embed_fn() -> Any:
    """Deterministic embed: each text gets a 4-d one-hot-ish vector keyed by content."""

    async def embed(texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for t in texts:
            lower = t.lower()
            vec = [
                1.0 if "prompt" in lower or "inject" in lower else 0.0,
                1.0 if "model family" in lower or "discover" in lower else 0.0,
                1.0 if "evade" in lower or "classifier" in lower or "bypass" in lower else 0.0,
                0.1,  # constant noise so vectors aren't zero
            ]
            vectors.append(vec)
        return vectors

    return embed


@pytest.fixture()
async def vector_search() -> AsyncIterator[ATLASVectorSearch]:
    techniques = parse_atlas_document(_document())
    search = ATLASVectorSearch(techniques, embed_fn=_fake_embed_fn())
    set_search(search)
    try:
        yield search
    finally:
        set_search(None)


# --- atlas_loader --------------------------------------------------------


def test_parse_document_resolves_relationships() -> None:
    by_id = {t.technique_id: t for t in parse_atlas_document(_document())}
    injection = by_id["AML.T0051"]
    assert injection.tactic == "AI Attack Staging"
    assert injection.mitigations == ["Input validation"]
    assert injection.case_studies == ["Bing Chat jailbreak (2023)"]
    assert injection.subtechniques == ["AML.T0051.000"]
    assert by_id["AML.T0014"].mitigations == []


def test_parse_document_prefixes_subtechniques_with_parent_name() -> None:
    by_id = {t.technique_id: t for t in parse_atlas_document(_document())}
    assert by_id["AML.T0051.000"].name == "Prompt Injection: Direct"


@pytest.mark.parametrize(
    "document",
    [
        [],
        {"format-version": "5.0.0", "techniques": {"AML.T0051": {"name": "x"}}},
        {"techniques": {"AML.T0051": {"name": "x"}}},
        {"format-version": "6.0.0", "techniques": {}},
    ],
)
def test_parse_document_rejects_unsupported_input(document: Any) -> None:
    with pytest.raises(AtlasLoadError):
        parse_atlas_document(document)


def test_bundled_release_loads() -> None:
    """The file we ship must parse — this is what broke silently before."""
    techniques = load_atlas_techniques()
    assert len(techniques) > 200
    by_id = {t.technique_id: t for t in techniques}
    assert by_id["AML.T0051"].name == "LLM Prompt Injection"
    assert by_id["AML.T0051.000"].name == "LLM Prompt Injection: Direct"
    assert all(t.description and t.tactic for t in techniques)
    assert any(t.mitigations for t in techniques)


async def test_concurrent_searches_embed_the_corpus_once() -> None:
    batches: list[int] = []

    async def embed(texts: list[str]) -> list[list[float]]:
        batches.append(len(texts))
        await asyncio.sleep(0)
        return [[1.0, 0.0] for _ in texts]

    techniques = parse_atlas_document(_document())
    search = ATLASVectorSearch(techniques, embed_fn=embed)
    await asyncio.gather(*(search.search("q") for _ in range(5)))
    assert batches.count(len(techniques)) == 1


# --- search_techniques ---------------------------------------------------


async def test_search_techniques_returns_relevant_first(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await search_techniques(query="prompt injection attack", max_results=2)

    parsed = json.loads(raw)
    techniques = [ATLASTechnique.model_validate(item) for item in parsed]
    assert techniques[0].technique_id == "AML.T0051"
    assert len(techniques) == 2


async def test_search_techniques_caps_at_max_results(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await search_techniques(query="evade classifier", max_results=1)

    parsed = json.loads(raw)
    assert len(parsed) == 1
    assert parsed[0]["technique_id"] == "AML.T0015"


async def test_search_techniques_returns_error_when_data_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ATLAS_DATA_PATH", "/nonexistent/ATLAS.yaml")
    set_search(None)  # force re-load on next access
    raw = await search_techniques(query="x", max_results=1)

    err = MCPToolError.model_validate_json(raw)
    assert err.error_type == "atlas_data_unavailable"
    assert err.retryable is False


# --- get_technique_detail ------------------------------------------------


async def test_get_technique_detail_valid_id(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await get_technique_detail(technique_id="AML.T0051")
    technique = ATLASTechnique.model_validate_json(raw)
    assert technique.name == "Prompt Injection"
    assert technique.url.endswith("/AML.T0051")


async def test_get_technique_detail_unknown_id_returns_error(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await get_technique_detail(technique_id="AML.T9999")
    err = MCPToolError.model_validate_json(raw)
    assert err.error_type == "not_found"
    assert "AML.T9999" in err.error
    assert err.retryable is False


# --- search_by_tactic ----------------------------------------------------


async def test_search_by_tactic_filters_correctly(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await search_by_tactic(tactic_name="AI Attack Staging")
    parsed = json.loads(raw)
    ids = sorted(item["technique_id"] for item in parsed)
    assert ids == ["AML.T0015", "AML.T0051"]


async def test_search_by_tactic_unknown_returns_empty(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await search_by_tactic(tactic_name="exfiltration")
    assert json.loads(raw) == []


async def test_search_by_tactic_is_case_insensitive(
    vector_search: ATLASVectorSearch,
) -> None:
    raw = await search_by_tactic(tactic_name="RECONNAISSANCE")
    parsed = json.loads(raw)
    assert len(parsed) == 1
    assert parsed[0]["technique_id"] == "AML.T0014"
