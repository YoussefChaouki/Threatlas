# ADR-0011 — Renommage de Threatlas en Mirador

**Date :** 2026-12-23 | **Statut :** Accepted | **Remplace :** ADR-0010

## Contexte

Le projet part en production publique : il lui faut un nom facile à retenir et des identifiants
libres (paquet, domaine, ressources Azure). « Mirador » est déjà pris sur PyPI, npm et plusieurs
domaines ; `mirador-ai` est libre sur PyPI et npm, ainsi que le domaine `mirador-ai.dev`
(vérifié en décembre 2026).

## Décision

Le projet s'appelle **Mirador** à l'écrit. Son nom technique public est `mirador-ai`.

- package Python `src/threatlas/` → `src/mirador/` (via `git mv`), imports `mirador.*`,
  distribution `mirador-ai` ;
- exception racine `ThreatlasBaseError` → `MiradorBaseError` ;
- traces Langfuse `mirador/session/{id}`, `mirador/{agent}` ;
- serveurs MCP `mirador-mcp-{arxiv,nvd,atlas,code-analysis}` ;
- Postgres : utilisateur, mot de passe et base `mirador` ;
- frontend : `mirador-frontend`, `MiradorGlyph`, `NEXT_PUBLIC_MIRADOR_API_URL`.

Le dépôt GitHub garde son nom pour l'instant, et les liens du code continuent de le viser. Son
renommage est une étape séparée : GitHub redirigera alors l'ancienne URL, tant qu'aucun autre
dépôt du compte ne reprend ce nom.

## Conséquences

- **Le paquet PyPI `mirador` est un autre projet** : ne pas l'installer dans le même
  environnement, les deux exposeraient potentiellement le même module.
- **Volume Postgres à recréer** : `docker compose down -v`, puis
  `docker compose --profile setup run --rm init`. La mémoire épisodique locale est perdue.
- **Variables d'env** : `POSTGRES_DSN` dans `.env`, et `NEXT_PUBLIC_THREATLAS_API_URL` →
  `NEXT_PUBLIC_MIRADOR_API_URL` dans `frontend/.env.local`.
- Toute config MCP externe doit utiliser les commandes `mirador-mcp-*`.
- Les traces Langfuse antérieures restent sous `threatlas/…`.
