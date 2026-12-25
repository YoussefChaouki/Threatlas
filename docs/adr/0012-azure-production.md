# ADR-0012 — Mise en production sur Azure

**Date :** 2026-12-25 | **Statut :** Accepted, pas encore appliqué sur un abonnement

## Contexte

Mirador ne tournait qu'en local, avec une clé OpenAI et un mot de passe de base dans un fichier
`.env`. L'objectif est de l'exploiter comme en entreprise, avec un crédit étudiant de 100 $.

## Décision

| Sujet | Choix | Raison |
|---|---|---|
| Exécution | Container Apps, zéro instance au repos | Pas de cluster à gérer, presque rien à payer sans trafic |
| Infrastructure | Terraform, un seul répertoire `infra/` | Relisible en pull request, destructible et recréable |
| Modèles | Microsoft Foundry, API v1 compatible OpenAI | Le code reste le même en local et sur Azure |
| Secrets | Identités managées, une par rôle | Ni clé de modèle ni mot de passe de base n'existe |
| Connexion | Microsoft Entra ID devant l'interface, liste de personnes | L'API est privée et n'a pas d'authentification à écrire |
| Déploiement | GitHub Actions par OIDC, approbation manuelle | Aucun secret Azure sur GitHub |
| Versions | Terraform crée, GitHub Actions change les images | Un déploiement ne peut pas modifier l'infrastructure |

L'API n'utilise Redis que pour son contrôle de santé. Il n'est donc pas déployé, et `REDIS_URL`
vide le désactive.

## Simplifications assumées

- **Base joignable depuis tout Azure.** La règle réseau n'exclut pas les autres clients d'Azure :
  la barrière est la connexion Entra. Un réseau privé la fermerait, contre un coût fixe.
- **Une région, un abonnement, une instance au plus.** Pas de reprise après la perte d'une région.
- **Un secret subsiste**, celui de la connexion Microsoft. Il est dans Key Vault, mais aussi dans
  l'état Terraform, dont le stockage est privé et sans clé d'accès.
- **Région imposée : West US 3.** L'abonnement étudiant n'autorise que cinq régions (Spain
  Central, Germany West Central, Denmark East, Belgium Central, West US 3), et c'est la seule
  des cinq qui propose `gpt-6-luna`. Elle n'offre, selon la documentation, que les petites tailles
  de base v2 : la plus petite a 1 Gio de mémoire, ce qui suffit pour 245 motifs.
- **Données hors d'Europe.** Les régions qui proposent `gpt-6-luna` sont en Amérique, et le type
  « Global Standard » peut traiter une requête dans une autre région.
- **Pas d'analyse de vulnérabilités des images** pour l'instant ; les dépendances sont auditées en CI.

## Limites jusqu'à l'étape 3

Une analyse s'exécute dans la requête HTTP : la couper l'interrompt, et un déploiement aussi. La
description de la cible passe dans l'URL du flux, donc dans d'éventuels journaux d'accès.
