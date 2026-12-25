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
| Modèle | `gpt-oss-120b`, vendu par Azure en paiement à l'usage | Le seul modèle généraliste récent avec un quota confortable sur l'abonnement étudiant |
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
  Central, Germany West Central, Denmark East, Belgium Central, West US 3), et
  c'est là que le quota de modèles a été vérifié. Elle n'offre, selon la documentation, que les petites tailles
  de base v2 : la plus petite a 1 Gio de mémoire, ce qui suffit pour 245 motifs.
- **Données hors d'Europe.** La région est aux États-Unis, et le type « Global Standard » peut
  traiter une requête dans une autre région.
- **Qualité non mesurée sur ce modèle.** L'évaluation publiée porte sur `gpt-6-luna`, refusé sur
  l'abonnement étudiant (« not supported in your subscription »). Elle ne vaut pas pour
  `gpt-oss-120b` : il faut la refaire avant d'annoncer un résultat en production. Une seule analyse réelle a été
  faite sur ce modèle, le 25 décembre 2026 (voir ADR-0008).
- **Pas d'analyse de vulnérabilités des images** pour l'instant ; les dépendances sont auditées en CI.

## Solution de secours

Si le modèle d'Azure ne convient pas, `openai_direct = true` fait appeler OpenAI directement, avec
`gpt-6-luna` par défaut. La clé est déposée à la main dans Key Vault, sans passer par Terraform.
Les embeddings utilisent le même modèle des deux côtés, donc la base reste valable.

## Limites jusqu'à l'étape 3

Une analyse s'exécute dans la requête HTTP : la couper l'interrompt, et un déploiement aussi. La
description de la cible passe dans l'URL du flux, donc dans d'éventuels journaux d'accès.
