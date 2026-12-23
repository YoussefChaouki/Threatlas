"""Parse the MITRE ATLAS v6 YAML release into :class:`ATLASTechnique` models.

ATLAS ships one YAML document per release. Techniques, tactics, mitigations
and case studies are mappings keyed by ATLAS id; the links between them live
in a separate ``relationships`` mapping, keyed by source id then by type:

    relationships:
      AML.M0004:
        mitigates:
          - {source: AML.M0004, target: AML.T0005, ...}

Unknown fields are ignored so that minor format releases keep loading. An
unexpected major version or an empty technique list raises, because silently
returning nothing is how the previous format change went unnoticed.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Final

import yaml
from schemas import ATLASTechnique

DEFAULT_DATA_PATH: Final[Path] = Path(__file__).resolve().parent / "data" / "ATLAS-2026.11.yaml"

_SUPPORTED_MAJOR: Final[str] = "6"
_TECHNIQUE_URL: Final[str] = "https://atlas.mitre.org/techniques/{id}"
# The C loader is ~10x faster on this 1.3 MB file but is not on every platform.
_YAML_LOADER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class AtlasLoadError(Exception):
    """Raised when the ATLAS release cannot be read or parsed."""


def load_atlas_techniques(path: str | Path = DEFAULT_DATA_PATH) -> list[ATLASTechnique]:
    """Read an ATLAS v6 YAML file and return one model per technique.

    Raises:
        AtlasLoadError: If the file is missing, not YAML, or not ATLAS v6.
    """
    path = Path(path)
    if not path.is_file():
        raise AtlasLoadError(f"ATLAS data not found at {path}")
    try:
        document = yaml.load(path.read_text(encoding="utf-8"), Loader=_YAML_LOADER)  # noqa: S506
    except (OSError, yaml.YAMLError) as exc:
        raise AtlasLoadError(f"failed to read ATLAS data: {exc}") from exc
    return parse_atlas_document(document)


def parse_atlas_document(document: Any) -> list[ATLASTechnique]:
    """Parse an in-memory ATLAS v6 document.

    Raises:
        AtlasLoadError: On an unsupported format version or no techniques.
    """
    if not isinstance(document, dict):
        raise AtlasLoadError("ATLAS document must be a mapping")
    version = str(document.get("format-version", ""))
    if version.split(".")[0] != _SUPPORTED_MAJOR:
        raise AtlasLoadError(f"unsupported ATLAS format-version: {version or 'missing'}")
    techniques = document.get("techniques")
    if not isinstance(techniques, dict) or not techniques:
        raise AtlasLoadError("ATLAS document contains no techniques")

    tactic_names = _names(document, "tactics")
    mitigation_names = _names(document, "mitigations")
    case_study_names = _names(document, "case-studies")

    tactics: dict[str, set[str]] = defaultdict(set)
    parents: dict[str, str] = {}
    children: dict[str, set[str]] = defaultdict(set)
    mitigations: dict[str, set[str]] = defaultdict(set)
    case_studies: dict[str, set[str]] = defaultdict(set)
    for kind, source, target in _links(document.get("relationships")):
        if kind == "achieves" and target in tactic_names:
            tactics[source].add(tactic_names[target])
        elif kind == "specializes":
            parents[source] = target
            children[target].add(source)
        elif kind == "mitigates" and source in mitigation_names:
            mitigations[target].add(mitigation_names[source])
        elif kind == "employs" and source in case_study_names:
            case_studies[target].add(case_study_names[source])

    technique_names = _names(document, "techniques")
    out: list[ATLASTechnique] = []
    for technique_id, raw in techniques.items():
        name = technique_names.get(technique_id)
        if name is None:
            continue
        # Sub-technique names ("Direct") mean nothing without their parent.
        parent_name = technique_names.get(parents.get(technique_id, ""))
        out.append(
            ATLASTechnique(
                technique_id=technique_id,
                name=f"{parent_name}: {name}" if parent_name else name,
                description=str(raw.get("description", "")).strip(),
                tactic=", ".join(sorted(tactics[technique_id])),
                subtechniques=sorted(children[technique_id]),
                case_studies=sorted(case_studies[technique_id]),
                mitigations=sorted(mitigations[technique_id]),
                url=_TECHNIQUE_URL.format(id=technique_id),
            )
        )
    return out


def _names(document: dict[str, Any], section: str) -> dict[str, str]:
    """Map id → display name for one top-level section."""
    entries = document.get(section)
    if not isinstance(entries, dict):
        return {}
    return {
        str(key): value["name"].strip()
        for key, value in entries.items()
        if isinstance(value, dict) and isinstance(value.get("name"), str)
    }


def _links(relationships: Any) -> Iterator[tuple[str, str, str]]:
    """Yield ``(type, source_id, target_id)`` for every relationship."""
    if not isinstance(relationships, dict):
        return
    for source, by_type in relationships.items():
        if not isinstance(by_type, dict):
            continue
        for kind, links in by_type.items():
            for link in links if isinstance(links, list) else []:
                if isinstance(link, dict) and isinstance(link.get("target"), str):
                    yield str(kind), str(source), link["target"]
