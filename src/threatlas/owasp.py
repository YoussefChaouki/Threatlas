"""OWASP Top 10 for LLM Applications, 2026 edition — single source of truth.

Category names and order follow the official release
(https://github.com/GenAI-Security-Project/GenAI-LLM-Top10). The summaries
are ours: they feed the Critic's prompts and the threat pattern library.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from threatlas.schemas.models import FocusArea

OWASP_VERSION: Final[str] = "2026"


@dataclass(frozen=True)
class OwaspCategory:
    """One OWASP LLM Top 10 entry."""

    code: str
    name: str
    summary: str
    # Focus area the Researcher should use to cover a gap in this category.
    focus_area: FocusArea


_CATEGORIES: Final[tuple[OwaspCategory, ...]] = (
    OwaspCategory(
        "LLM01",
        "Prompt Injection",
        "Untrusted input changes the model's behaviour, either typed directly by a user or "
        "hidden in content the application retrieves, such as web pages, documents, images "
        "or stored memory.",
        FocusArea.INJECTION,
    ),
    OwaspCategory(
        "LLM02",
        "Sensitive Information Disclosure",
        "The application reveals personal data, credentials, proprietary content or training "
        "data through model outputs, logs or responses meant for another user.",
        FocusArea.DATA_LEAKAGE,
    ),
    OwaspCategory(
        "LLM03",
        "Excessive Agency",
        "Tools, plugins or agents hold more functionality, permissions or autonomy than they "
        "need, so a wrong or manipulated output leads to a damaging action without human "
        "approval.",
        FocusArea.OTHER,
    ),
    OwaspCategory(
        "LLM04",
        "Supply Chain",
        "Third-party models, adapters, datasets, packages or deployment pipelines are "
        "compromised, tampered with or outdated before they reach the application.",
        FocusArea.SUPPLY_CHAIN,
    ),
    OwaspCategory(
        "LLM05",
        "Data and Model Poisoning",
        "Pre-training, fine-tuning or embedding data is manipulated to plant backdoors, "
        "biases or vulnerabilities in the model's behaviour.",
        FocusArea.SUPPLY_CHAIN,
    ),
    OwaspCategory(
        "LLM06",
        "Unbounded Consumption",
        "Missing limits on inference let an attacker degrade the service, run up its costs, "
        "or query it enough to replicate the model.",
        FocusArea.DENIAL_OF_SERVICE,
    ),
    OwaspCategory(
        "LLM07",
        "Misinformation",
        "False or fabricated output looks credible and drives decisions or actions because "
        "nobody verifies it.",
        FocusArea.OTHER,
    ),
    OwaspCategory(
        "LLM08",
        "Hidden Context Exposure",
        "System prompts, tool schemas or other hidden operational context leak and expose "
        "secrets, internal rules or controls that relied on staying hidden.",
        FocusArea.DATA_LEAKAGE,
    ),
    OwaspCategory(
        "LLM09",
        "Vector and Embedding Weaknesses",
        "Weak access control or integrity in a vector store lets one tenant read another's "
        "data, or lets poisoned documents steer retrieval-augmented answers.",
        FocusArea.DATA_LEAKAGE,
    ),
    OwaspCategory(
        "LLM10",
        "Improper Output Handling",
        "Model output reaches a browser, shell, database or other system without validation "
        "or encoding, which enables XSS, SSRF, injection or code execution.",
        FocusArea.INJECTION,
    ),
)

OWASP_LLM_TOP10: Final[dict[str, OwaspCategory]] = {c.code: c for c in _CATEGORIES}
