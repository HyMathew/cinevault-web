# Architecture CineVault Web

Ce document décrit l’architecture du service de présentation `cinevault-web`, ses frontières avec `cinevault-api` et le stockage, ses contrôles de sécurité et ses exigences d’exploitation.

- **Jalon** : livraison GitHub du 10 décembre 2026 (gel visé : 7 décembre 2026).
- **Référence** : `b92c7fa2fa7093903d7c9cffcfd5cfe3e8e40a29`.
- **Accueil du dépôt** : [README.md](../README.md).

## Vue d’ensemble Web / API / stockage

`cinevault-web` est une application Flask/Jinja rendue côté serveur et exposée par Gunicorn. Elle orchestre l’interface HTML, la protection CSRF, le relais du jeton Bearer et la validation structurelle des réponses reçues. Elle ne possède aucun pilote de base de données et n’ouvre jamais le fichier de persistance : toutes les lectures et mutations métier transitent par [app/api_client.py](../app/api_client.py) vers `cinevault-api`.

```mermaid
flowchart LR
    browser["Navigateur : HTML natif, formulaires, cookies session et cinevault_auth"]
    web["cinevault-web : Flask / Jinja / Gunicorn (UID 10001)"]
    health["GET /health : processus Web uniquement"]
    api["cinevault-api : Autorité métier, RBAC, verrous et contrats HTTP"]
    storage["Persistance sélectionnée dans l'API : JSON ou MongoDB"]
    ext["Wikidata / Wikimedia Commons : optionnel"]

    browser -->|"HTTP/HTTPS · CSRF + cookie cinevault_auth"| web
    web -.->|"Liveness locale sans sonde API"| health
    web -->|"HTTP/JSON · /api/films* ou /api/v1/* · Bearer / HMAC client"| api
    api -->|"Lecture / écriture atomique"| storage
    api -.->|"Métadonnées et cache frais"| ext
    browser -.->|"Affiches autorisées · CSP img-src · no-referrer"| ext
```

## Drapeau `ENTERPRISE_ENABLED` et persistance côté API

Deux axes de configuration sont strictement indépendants :

1. **Sélection des contrats et fonctionnalités (`ENTERPRISE_ENABLED`)** : configurée de manière concordante sur le Web et l’API.
2. **Sélection du moteur de persistance** : configurée exclusivement dans [cinevault-api](https://github.com/HyMathew/cinevault-api). Le service Web ignore quel stockage est actif derrière l’API.

| Dimension | Mode pédagogique par défaut (`ENTERPRISE_ENABLED` inactif) | Mode Enterprise (`ENTERPRISE_ENABLED=true`) |
| --- | --- | --- |
| Contrats API consommés | `/api/films`, `/api/films/<id>` | `/api/v1/*` (catalogue, éditions, exemplaires, comptes, collections, prêts, réservations, transfert, statistiques, recommandations, métadonnées, inventaire) |
| Parcours Web activés | Accueil simple, catalogue, formulaire film, fiche, `/page-simple` (exercices RT0705 A/B/C) | Catalogue enrichi, fiche film/éditions, Atlas `/explorer`, Séance `/seance`, collections `/ma-collection`, circulation, Studio `/mon-espace`, `/decouvrir`, `/transfert`, `/metadonnees`, `/inventaire/*`, comptes et administration |
| Persistance côté Web | Aucune | Aucune |
| Persistance côté API | Stockage géré par l’API (fichier JSON) | Stockage géré par l’API (**JSON** ou **MongoDB**) |

Des parcours Enterprise ont été exécutés sur les deux backends **JSON** et **MongoDB** côté API. Côté `cinevault-web`, les tests unitaires et de présentation isolent le service avec un client API simulé ; ils ne remplacent pas les essais d’intégration interservices menés contre une instance réelle de l’API.

## Parcours utilisateur et découpage applicatif

La factory [app/__init__.py](../app/__init__.py) enregistre le blueprint principal `pages` puis, uniquement lorsque `ENTERPRISE_ENABLED=true`, installe les blueprints Enterprise (et le manifeste optionnel `CINEVAULT_DEMO_MEDIA`).

| Parcours | Routes Web principales | Modules Web | Endpoints API principaux | Documentation |
| --- | --- | --- | --- | --- |
| Catalogue et accueil | `/`, `/films`, `/films?view=manage`, `/recherche/films` | [app/routes.py](../app/routes.py), [app/programme.py](../app/programme.py) | `GET /api/v1/movies`, `GET /api/v1/posters` | [member-presentation.md](member-presentation.md) |
| Fiche film, éditions et exemplaires | `/films/<id>`, `/films/<id>/editions/*`, `/films/<id>/exemplaires/*` | [app/routes.py](../app/routes.py), [app/edition_presenter.py](../app/edition_presenter.py) | `GET /api/v1/movies/<id>`, `/api/v1/copies`, `/api/v1/availability`, `/api/v1/inventory/movies/<id>` | [member-presentation.md](member-presentation.md) |
| Atlas et Séance | `/explorer`, `/seance` | [app/routes.py](../app/routes.py), [app/atlas.py](../app/atlas.py) | `GET /api/v1/movies`, `GET /api/v1/movies/<id>` (pivot) | [DESIGN.md](../DESIGN.md) |
| Collections privées (« The Vault ») | `/ma-collection`, `/ma-collection/listes`, `/ma-collection/ajouter`, `/ma-collection/<id>/*` | [app/personal.py](../app/personal.py) | `GET/POST/PUT/DELETE /api/v1/collections*`, `/api/v1/collections/shelves` | [collections.md](collections.md), [workspace-presentation.md](workspace-presentation.md) |
| Prêts, réservations et reprise 503 | `/emprunts*`, `/films/<id>/emprunter`, `/reservations*`, `/films/<id>/reserver` | [app/lending.py](../app/lending.py) | `/api/v1/loans*`, `/api/v1/reservations*` | [loans.md](loans.md), [reservations.md](reservations.md), [lending-recovery.md](lending-recovery.md) |
| Mon espace, Studio et Découverte | `/mon-espace`, `/mon-espace?scope=all`, `/decouvrir` | [app/insights.py](../app/insights.py) | `GET /api/v1/statistics`, `GET /api/v1/recommendations` | [insights.md](insights.md), [design/FINAL_CUT_STUDIO.md](design/FINAL_CUT_STUDIO.md) |
| Transfert du catalogue | `/transfert`, `/transfert/export` | [app/transfer.py](../app/transfer.py) | `POST /api/v1/catalogue/import`, `GET /api/v1/catalogue/export` | [transfer.md](transfer.md) |
| Métadonnées externes | `/metadonnees`, `/metadonnees/<QID>` | [app/metadata_views.py](../app/metadata_views.py) | `GET /api/v1/metadata/search`, `/api/v1/metadata/<QID>` | [metadata.md](metadata.md) |
| Inventaire et étiquettes QR | `/inventaire/identifier`, `/inventaire/exemplaires/<uuid>/*` | [app/scan.py](../app/scan.py) | `GET /api/v1/inventory/lookup` | [app/scan.py](../app/scan.py) |
| Comptes et administration | `/inscription`, `/connexion`, `/deconnexion`, `/profil*`, `/administration*` | [app/accounts.py](../app/accounts.py) | `/api/v1/auth/*`, `/api/v1/me*`, `/api/v1/users*` | [accounts.md](accounts.md), [client-context.md](client-context.md) |
| Exercices RT0705 (mode legacy) | `/page-simple`, `/films/nouveau`, `/films/<id>` | [app/routes.py](../app/routes.py), [app/forms.py](../app/forms.py) | `/api/films`, `/api/films/<id>` | [README.md](../README.md#exercices-rt0705) |

## Contrôles RBAC, CSRF, contrats et résilience

### Identité, RBAC et séparation des responsabilités

- **Cookie Bearer distinct** : après connexion, le jeton opaque émis par l’API est placé dans le cookie `cinevault_auth` (`HttpOnly`, `SameSite=Lax`, `Secure` lorsque `COOKIE_SECURE=true`, durée maximale 8 h). Il n’apparaît jamais dans le cookie de session Flask, dans le HTML ni dans les URL.
- **Relais strict** : `APIClient` transmet `Authorization: Bearer` uniquement vers `API_URL` configuré et refuse toute redirection HTTP (`allow_redirects=False`).
- **Autorité RBAC côté API** : à chaque requête authentifiée, `load_identity` consulte `GET /api/v1/me`. Les gardes Web (`require_manager`, contrôle `admin` sur `/administration`, restriction de `/films?view=manage` et `/mon-espace?scope=all`) filtrent la présentation et retirent les paramètres purement visuels (`view`, `display`) avant appel API, mais **l’API revérifie systématiquement chaque permission, propriété et transition**. Le navigateur ne fournit jamais de rôle, `owner_id`, `borrower_id` ou `user_id` comme preuve d’identité.
- **Contexte réseau du visiteur** : pour `/api/v1/auth/login` et `/api/v1/auth/register`, si `CLIENT_CONTEXT_KEY_FILE` (ou `CLIENT_CONTEXT_KEY`) est configuré, `APIClient` signe par HMAC-SHA256 l’adresse IP canonique observée (`request.remote_addr`), l’horodatage Unix (écart maximal 30 s vérifié côté API), la méthode, le chemin et le SHA-256 du corps JSON. Aucun en-tête `X-Forwarded-For` envoyé par le navigateur n’est recopié comme preuve d’adresse ([client-context.md](client-context.md)).

### Protection CSRF, secrets et en-têtes HTTP

- **CSRF** : le cookie de session Flask signé porte un `csrf_token` vérifié en temps constant (`hmac.compare_digest`) avant tout `POST`, `PUT`, `PATCH` ou `DELETE` ([app/__init__.py](../app/__init__.py)). Une connexion réussie régénère la session ; déconnexion et changement de mot de passe la ferment.
- **Clés de session** : `SECRET_KEY_FILE` (prioritaire) ou `SECRET_KEY` doivent fournir au moins 32 octets UTF-8 ou bruts sans transformation ; `SECRET_KEY_FALLBACKS` permet la rotation ordonnée des cookies sans chargement automatique d’anciennes clés ([README.md](../README.md#configuration)).
- **En-têtes de sécurité** : `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Content-Security-Policy` restrictive (`default-src 'self'`, `img-src 'self' https://upload.wikimedia.org https://thumb.wikimedia.org`, `object-src 'none'`, `base-uri 'none'`, `frame-ancestors 'none'`, `form-action 'self'`, plus le hachage SHA-256 exact de la règle `@view-transition` sur catalogue et fiche en mode Enterprise). Les routes authentifiées, de comptes, de collections, de circulation, de transfert et d’inventaire renvoient `Cache-Control: no-store`.
- **Transfert multipart borné** : sur `/transfert`, le serveur Web lit au plus 1 Mio + 1 octet, valide l’UTF-8 sans utiliser le nom de fichier reçu, et relaie un corps JSON vers l’API.

### Contrats JSON, concurrence et incertitude réseau

- **Validation structurelle côté client** : [app/response_contracts.py](../app/response_contracts.py) vérifie la structure des réponses JSON consommées par `APIClient` avant rendu Jinja ; une réponse mal formée produit une erreur `503` maîtrisée sans fuite technique.
- **Verrouillage optimiste et idempotence** : les modifications et suppressions Enterprise transmettent `If-Match` (ETag). Les créations de prêts, réservations, exemplaires et les imports transmettent `Idempotency-Key`.
- **Aucun retry automatique** : en cas de délai dépassé (`timeout=(2, 5)` par défaut, `(2, 25)` uniquement pour les appels susceptibles d’attendre Wikidata) ou de réponse `503`, aucune mutation n’est rejouée automatiquement. Les formulaires conservent la saisie et, pour prêts/réservations, la page de reprise conserve film, action et clé d’opération pour vérification préalable puis réessai manuel ([lending-recovery.md](lending-recovery.md)).
- **Télémétrie HTTP** : [app/telemetry.py](../app/telemetry.py) émet une ligne JSON par réponse sur le flux WSGI (`service`, `request_id` renvoyé dans `X-Request-ID`, `method`, `route`, `status`, `duration_ms` et jusqu’à huit `api_request_ids` UUIDv4 reçus de l’API).

## Exigences Docker, Swarm, `/health` et profil public Vercel

### Image d’exécution et exigences Docker / Swarm

- **Image spécialisée** : [Dockerfile](../Dockerfile) utilise un build multi-étapes basé sur `python:3.13-alpine` et `alpine:3.24` fixés par digest, des wheels vérifiées par SHA-256 ([docker/python-runtime.txt](../docker/python-runtime.txt)), des archives APK vérifiées hors réseau (`docker/alpine-runtime/*.sha256`), l’omission de `sqlite3`, un compte verrouillé non privilégié (`UID/GID 10001`) et Gunicorn (`--workers 2`, port `5000`). Voir [runtime.md](runtime.md) et [quality.md](quality.md).
- **Contrôle avant distribution** : [scripts/check_image.py](../scripts/check_image.py) vérifie le démarrage non root, le `HEALTHCHECK`, le nettoyage et le seuil Grype High/Critical sur l’archive immuable avant toute publication ([scripts/publish_image.py](../scripts/publish_image.py)).
- **Exigences de déploiement Compose / Swarm** (définies dans [cinevault-infra-report](https://github.com/HyMathew/cinevault-infra-report)) :
  - réseau interne dédié entre `cinevault-web` et `cinevault-api`, avec `API_URL` résolu sur le DNS interne ;
  - injection des secrets hors dépôt (`SECRET_KEY_FILE`, `CLIENT_CONTEXT_KEY_FILE`) et activation coordonnée de `ENTERPRISE_ENABLED` et `CLIENT_CONTEXT_REQUIRED=true` côté API ;
  - horloges synchronisées entre nœuds (fenêtre de 30 s pour la signature du contexte visiteur) ;
  - terminaison TLS en façade et `COOKIE_SECURE=true` pour toute exposition sur un réseau non fiable ;
  - déploiement par digest d’image immuable (`@sha256:...`).

Ce document décrit les exigences et la configuration du code ; il ne revendique ni résultat de pipeline GitHub Actions ni déploiement Swarm réussi sans preuve d’exécution rattachée.

### Limite explicite de `GET /health`

La route `GET /health` dans [app/routes.py](../app/routes.py) renvoie `{"status": "ok"}` sans appeler `cinevault-api`. Elle sert uniquement de contrôle de vivacité du processus Flask/Gunicorn (notamment pour le `HEALTHCHECK` du conteneur) et **ne garantit ni la joignabilité de l’API, ni la validité des clés partagées, ni la disponibilité du stockage JSON ou MongoDB**.

### Séparation d’un profil public Vercel en préparation

Un profil public **Vercel** est en préparation pour une démonstration vitrine distincte. Il est **architecturalement séparé** de ce dépôt `cinevault-web` (application Flask/Jinja conteneurisée destinée à un déploiement Docker/Swarm couplé à `cinevault-api`). Aucune URL publique active ni mise en production Vercel n’est revendiquée ici.

## Localisation des tests, contrats, modèles et dépôt d’infrastructure

| Domaine | Emplacement / lien stable | Portée et limites |
| --- | --- | --- |
| Tests Web isolés | [tests/](../tests/) (dont [test_exercices_pedagogiques.py](../tests/test_exercices_pedagogiques.py), [test_web.py](../tests/test_web.py), [test_accounts.py](../tests/test_accounts.py), [test_enterprise_catalogue.py](../tests/test_enterprise_catalogue.py), [test_personal.py](../tests/test_personal.py), [test_lending.py](../tests/test_lending.py), [test_reservations.py](../tests/test_reservations.py), [test_transfer.py](../tests/test_transfer.py), [test_insights.py](../tests/test_insights.py), [test_metadata.py](../tests/test_metadata.py), [test_client_context.py](../tests/test_client_context.py), [test_inventory_scan.py](../tests/test_inventory_scan.py), [test_member_presentation.py](../tests/test_member_presentation.py), [test_workspace_presentation.py](../tests/test_workspace_presentation.py)) | Client API simulé et données fictives ; ne prouve pas seul la persistance API ni le rendu de tous les navigateurs |
| Contrats consommés côté Web | [app/api_client.py](../app/api_client.py) et [app/response_contracts.py](../app/response_contracts.py) | Vérification structurelle des réponses consommées par les vues Flask/Jinja |
| Contrat API et modèles de données | [cinevault-api](https://github.com/HyMathew/cinevault-api) (`docs/openapi-v1.json`, `schemas/catalogue-v2.schema.json`, `schemas/catalogue-transfer-v1.schema.json`, moteurs JSON et MongoDB) | Source d’autorité des schémas, règles métier, persistance et conformité OpenAPI |
| Déploiement, intégration et rapport infra | [cinevault-infra-report](https://github.com/HyMathew/cinevault-infra-report) | Stacks Docker Compose et Docker Swarm, réseau/TLS/secrets, intégration interservices, documents de conception et rapport d’infrastructure |
| Contrôles qualité et documentation | [scripts/check_docs.py](../scripts/check_docs.py), [scripts/check_lock.py](../scripts/check_lock.py), [scripts/audit_dependencies.py](../scripts/audit_dependencies.py), [scripts/check_image.py](../scripts/check_image.py), [quality.md](quality.md) | Vérifications locales reproductibles ; une configuration CI ne remplace pas une exécution distante liée à son commit |
