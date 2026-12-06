# ADR-0010 — Renommage de NEXUS en Threatlas

**Date :** 2026-12-05 | **Statut :** Accepted

## Contexte

ThreatModeler Nexus, un produit commercial de threat modeling, a été lancé en juin 2026. Il
occupe le même espace que ce projet (analyse de surfaces d'attaque / threat modeling), ce qui
crée un risque de confusion de nom et de marque. Threatlas n'est pas affilié à ThreatModeler
ni à ThreatModeler Nexus.

## Décision

Renommer le projet de NEXUS en **Threatlas** partout dans le dépôt :

- package Python `src/nexus/` → `src/threatlas/` (via `git mv`, historique conservé),
  distribution `threatlas`, imports `threatlas.*` ;
- exception racine `NexusBaseError` → `ThreatlasBaseError` ;
- traces Langfuse `threatlas/session/{id}`, `threatlas/{agent}` ;
- serveurs MCP `threatlas-mcp-{arxiv,nvd,atlas,code-analysis}` (nom de distribution, nom
  `FastMCP` et script console) ;
- Postgres : utilisateur, mot de passe et base `threatlas` (compose, CI, DSN par défaut) ;
- frontend : `threatlas-frontend`, `ThreatlasGlyph`, wordmark, variable
  `NEXT_PUBLIC_THREATLAS_API_URL`.

Le dépôt GitHub est renommé `YoussefChaouki/Threatlas` ; GitHub redirige l'ancienne URL
`YoussefChaouki/Nexus`. Seul le nom du dossier local reste inchangé.

## Conséquences

- **Volume Postgres à recréer** : l'utilisateur et la base ne sont créés qu'au premier démarrage
  sur un volume vide. `docker compose down -v`, puis relancer `scripts/ingest_patterns.py` pour
  repeupler la mémoire sémantique. La mémoire épisodique locale est perdue.
- **Variables d'env** : `POSTGRES_DSN` (credentials `threatlas`) dans `.env`, et
  `NEXT_PUBLIC_NEXUS_API_URL` → `NEXT_PUBLIC_THREATLAS_API_URL` dans `frontend/.env.local`.
- **Commandes des serveurs MCP renommées** : `nexus-mcp-*` → `threatlas-mcp-*`. Toute
  config MCP externe qui les appelle par leur ancien nom doit être mise à jour.
- Les traces Langfuse antérieures restent sous les anciens noms `nexus/…`.
- L'environnement local doit réinstaller le package (`pip install -e ".[dev]"`).
