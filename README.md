# CineVault Web

Service de présentation Flask/Jinja de CineVault. Il communique exclusivement avec une API HTTP séparée (`cinevault-api`) et n’accède jamais directement au stockage (ni fichier JSON ni base MongoDB). Le mode pédagogique legacy est actif par défaut ; `ENTERPRISE_ENABLED=true` active comptes, catalogue partagé, éditions, exemplaires, Atlas, collections privées, prêts, réservations, import/export, tableau de bord, découverte, recherche externe et inventaire, lorsque le backend est configuré au même mode. Le profil HTTPS est qualifié en staging et en démonstration isolée sur RemoteLabz, distinctement de v1. La joignabilité et la confiance de la CA du laboratoire restent à vérifier depuis le poste évaluateur.

- **Jalon documentaire** : livraison GitHub du 10 décembre 2026 (gel visé : 7 décembre 2026).
- **Candidat universitaire** : [portail de livraison](https://hymathew.github.io/cinevault-infra-report/) · [preuves exactes CI et Swarm](https://github.com/HyMathew/cinevault-infra-report/blob/quality/cinevault-v2/evidence/public/university-delivery-qualification-20261202.json).
- **Runtime qualifié** : [Web `049fae6`](https://github.com/HyMathew/cinevault-web/commit/049fae6e4e6abd28ee31356c4466ba50216c3a49), [CI et image signée](https://github.com/HyMathew/cinevault-web/actions/runs/46983819053). Les mises à jour documentaires postérieures ne changent pas le runtime ni son digest. L’acceptation artistique Magnum Opus reste distincte.
- **Référence historique de la documentation** : `b92c7fa2fa7093903d7c9cffcfd5cfe3e8e40a29`.
- **Architecture détaillée et diagramme Mermaid** : [docs/architecture.md](docs/architecture.md).

## Écosystème CineVault

CineVault est réparti sur trois dépôts GitHub cohérents :

| Dépôt | Rôle | Localisation des éléments clés |
| --- | --- | --- |
| [cinevault-web](https://github.com/HyMathew/cinevault-web) *(ce dépôt)* | Présentation Flask/Jinja, formulaires natifs, sessions CSRF, relais Bearer | Parcours et client HTTP ([app/routes.py](app/routes.py), [app/api_client.py](app/api_client.py)), contrôles structurels ([app/response_contracts.py](app/response_contracts.py)), tests isolés ([tests/](tests/)), architecture ([docs/architecture.md](docs/architecture.md)) |
| [cinevault-api](https://github.com/HyMathew/cinevault-api) | Autorité métier, RBAC, contrats HTTP, persistance JSON ou MongoDB | Contrat OpenAPI v1 (`docs/openapi-v1.json`), schémas et modèles de données (`schemas/catalogue-v2.schema.json`, `schemas/catalogue-transfer-v1.schema.json`), moteurs de stockage et tests API |
| [cinevault-infra-report](https://github.com/HyMathew/cinevault-infra-report) | Orchestration Docker Compose / Docker Swarm, intégration et rapport | Configurations Compose et Swarm, topologie réseau/secrets/TLS, campagnes d’intégration interservices, références de conception et rapport d’infrastructure |

## Parcours et architecture fonctionnelle

### Parcours utilisateur (mode Enterprise)

- **Accueil et catalogue** (`/`, `/films`, `/recherche/films`) : accueil éditorial (Spotlight et sélections programmées), catalogue en grille d’affiches ou en liste avec recherche et filtres GET, affichage explicite de la disponibilité projetée par l’API (jamais déduite du total d’exemplaires). Les rôles de gestion disposent de l’inventaire via `/films?view=manage` ; ce paramètre de présentation est vérifié côté web et n’est jamais envoyé à l’API. Voir [catalogue membre et navigation contextuelle](docs/member-presentation.md).
- **Fiche film, éditions et exemplaires** (`/films/<id>`, `/films/<id>/editions/*`, `/films/<id>/exemplaires/*`) : disponibilité réelle, actions de prêt, réservation ou ajout à la collection placées avant le synopsis ; détail des éditions et exemplaires physiques, et [inspecteur de boîtier à mouvement optionnel GSAP](docs/quality/VAULT_EDITION_MOTION.md) ; liens de retour local validés (`return_to`).
- **Atlas** (`/explorer`) : exploration chronologique du fonds par décennies avec quantités réelles, filtres cumulables (genre, support, disponibilité, durée ou pays sur médias déclarés) et navigation par film pivot (même décennie, réalisation, interprète ou genre). Chronologie relationnelle D3 7.9.2 optionnelle, chargée au geste, avec [liste et légende de repli](docs/quality/ATLAS_CHRONOLOGY.md). Le rendu HTML reste utilisable sans JavaScript.
- **Séance et Feuille de cabine** (`/seance`, `/seance/programme`). Filtrez les films par durée, genre, décennie et support. Le prêt possible par support est une borne lue dans l’API. Parcourez les résultats du fonds, puis préparez un programme imprimable avec deux titres et un entracte facultatif. La feuille travaille sur les 100 premiers titres du catalogue. Une durée inconnue laisse le total indéterminé. Le parcours est en lecture seule.
- **Collections privées (« The Vault »)** (`/ma-collection`, `/ma-collection/listes`) : cinq catégories propres à chaque membre connecté (`owned`, `favorite`, `watched`, `watchlist`, `custom`), déclaration de listes personnalisées (jusqu’à 50), affichage en étagère ou en liste avec boîtier facultatif pour les supports physiques déclarés, sans jamais modifier les exemplaires partagés. Voir [collections privées](docs/collections.md).
- **Circulation, espace membre et gestion** : demandes et validations de prêts (`/emprunts`), file de réservations FIFO (`/reservations`), tableau de bord membre et vue Studio (`/mon-espace`, `/decouvrir`), import/export JSON et CSV (`/transfert`), proposition Wikidata et affiches en cache (`/metadonnees`), identification et étiquettes QR d’inventaire (`/inventaire/identifier`), comptes et administration (`/connexion`, `/inscription`, `/profil`, `/administration`).

### Distinction entre `ENTERPRISE_ENABLED` et persistance côté API

Ne pas confondre le mode fonctionnel avec le moteur de stockage :

- **`ENTERPRISE_ENABLED`** est un drapeau applicatif Web/API qui sélectionne les **contrats HTTP et fonctionnalités** : inactif par défaut (parcours pédagogique legacy `/api/films*`), ou `true` (parcours et contrats Enterprise `/api/v1/*`).
- **La persistance est sélectionnée exclusivement dans l’API** (`cinevault-api`) : le service Web consomme les mêmes contrats JSON quel que soit le stockage configuré côté backend. Des parcours Enterprise ont été exécutés sur les deux backends **JSON** et **MongoDB** côté API.

```mermaid
flowchart LR
    browser["Navigateur"] --> web["cinevault-web : Flask / Jinja / Gunicorn"]
    web -->|"HTTP/JSON · legacy ou /api/v1/*"| api["cinevault-api : Autorité métier et RBAC"]
    api --> store["Persistance côté API : JSON ou MongoDB"]
```

Le diagramme détaillé (flux CSRF/Bearer, contexte visiteur, médias externes, reprise 503) figure dans [docs/architecture.md](docs/architecture.md).

## Démarrage rapide et tests

Créer un environnement virtuel Python 3.13, installer [requirements-dev.txt](requirements-dev.txt), puis définir `SECRET_KEY` (valeur aléatoire locale d’au moins 32 octets, hors dépôt) et `API_URL` :

```bash
python -m venv .venv
# Linux / macOS : source .venv/bin/activate
# Windows PowerShell : .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Lancer le serveur de développement local (après export de `SECRET_KEY` et `API_URL` dans la session) :

```bash
flask --app 'app:create_app()' run --port 5000
```

Exécuter la suite de tests web isolée :

```bash
python -m pytest -q
```

Les tests de [tests/](tests/) utilisent un faux client API pour isoler le service web. Les vérifications interservices (contre `cinevault-api` réel sur JSON ou MongoDB) et les vérifications navigateur sont distinctes. Principaux fichiers de tests :

- Exercices pédagogiques et socle : [tests/test_exercices_pedagogiques.py](tests/test_exercices_pedagogiques.py), [tests/test_web.py](tests/test_web.py)
- Comptes, contexte client et RBAC : [tests/test_accounts.py](tests/test_accounts.py), [tests/test_client_context.py](tests/test_client_context.py)
- Catalogue, présentation, collections et parcours : [tests/test_enterprise_catalogue.py](tests/test_enterprise_catalogue.py), [tests/test_member_presentation.py](tests/test_member_presentation.py), [tests/test_workspace_presentation.py](tests/test_workspace_presentation.py), [tests/test_personal.py](tests/test_personal.py)
- Circulation, transfert, insights, métadonnées et inventaire : [tests/test_lending.py](tests/test_lending.py), [tests/test_reservations.py](tests/test_reservations.py), [tests/test_transfer.py](tests/test_transfer.py), [tests/test_insights.py](tests/test_insights.py), [tests/test_metadata.py](tests/test_metadata.py), [tests/test_inventory_scan.py](tests/test_inventory_scan.py)

Les formulaires utilisent un jeton CSRF en session et conservent la saisie en cas d’erreur. Les champs sont validés côté interface ([app/forms.py](app/forms.py)) et revérifiés par l’API, qui reste la source de vérité. Les mutations ne sont pas rejouées automatiquement après un délai dépassé : leur résultat peut être incertain et doit être vérifié avant une nouvelle tentative (voir [reprise des demandes après un résultat incertain](docs/lending-recovery.md)).

## Configuration

Aucune valeur secrète ne doit être versionnée dans le dépôt.

- `SECRET_KEY` : obligatoire, valeur aléatoire persistante et confidentielle d’au moins 32 octets UTF-8 ; ne jamais la versionner. La configuration Python accepte aussi des `bytes` d’au moins 32 octets.
- `SECRET_KEY_FILE` : fichier privé d’au moins 32 octets, prioritaire sur `SECRET_KEY` ; utilisé par le mode Compose de test Enterprise.
- `ENTERPRISE_ENABLED=true` : active les routes, écrans et contrats Enterprise ; configurer aussi le backend au même mode avant activation. Ne choisit pas le moteur de persistance côté API.
- `API_URL` : URL interne de l’API, `http://cinevault-api:8000` par défaut ; ajuster selon le DNS de la stack.
- `COOKIE_SECURE=true` : à activer lorsque le navigateur accède au service par HTTPS.
- `CLIENT_CONTEXT_KEY_FILE` : clé dédiée partagée avec l’API pour [signer la source du visiteur](docs/client-context.md) ; au moins 32 octets, hors dépôt (la configuration Python accepte aussi `CLIENT_CONTEXT_KEY` en `bytes`, prioritaire). L’API exige ce contexte en déploiement avec `CLIENT_CONTEXT_REQUIRED=true`.
- `CINEVAULT_DEMO_MEDIA` : optionnel en mode Enterprise ; chemin absolu vers un manifeste JSON local de médias WebP vérifiés par SHA-256 pour un catalogue de démonstration jetable ([app/demo_media.py](app/demo_media.py)).

La validation de la clé de session est commune à la configuration, à l’environnement et au fichier, y compris en mode test. Les types autres que `str`/`bytes`, clés vides, trop courtes ou textes non encodables en UTF-8 refusent le démarrage sans afficher la valeur. Le fichier est lu comme des octets bruts : aucun espace, saut de ligne ou octet n’est retiré. Une clé valide conserve sa valeur, son type et les signatures de session existantes ; elle n’est ni remplacée ni régénérée. La longueur minimale ne prouve pas l’entropie : générer la clé avec un générateur cryptographiquement sûr et la garder stable hors dépôt.

Si la configuration Python utilise `SECRET_KEY_FALLBACKS` pour une rotation Flask, fournir une liste ou un tuple d’anciennes clés valides, chacune soumise à la même limite de 32 octets. Leur ordre et leurs valeurs sont conservés : les anciens cookies peuvent être lus et les nouveaux restent signés avec la clé courante. `None` ou une séquence vide n’active aucun fallback ; aucune ancienne clé n’est chargée automatiquement.

Le point `GET /health` vérifie uniquement que le processus web répond (`{"status": "ok"}`) ; il ne sonde pas l’API et ne prouve ni la disponibilité de l’API ni l’état du stockage.

## Sécurité, Docker/Swarm et périmètre de déploiement

- **Contrôles RBAC et CSRF** : l’API demeure l’autorité pour les permissions, l’expiration et les règles métier ; le frontend ne transmet aucun rôle ni identifiant de propriétaire (`owner_id`, `borrower_id`, `user_id`) comme preuve d’identité. Le jeton opaque de session API réside dans le cookie `cinevault_auth` (`HttpOnly`, `SameSite=Lax`, `Secure` sous HTTPS, 8 h), distinct du cookie de session Flask qui porte uniquement le jeton CSRF vérifié sur chaque requête mutante (`POST`, `PUT`, `PATCH`, `DELETE`).
- **Docker et exigences Swarm** : le [Dockerfile](Dockerfile) construit un runtime non privilégié (`UID/GID 10001`) basé sur Python 3.13 Alpine et Alpine 3.24 fixés au digest, sans `sqlite3`, servi par Gunicorn sur le port `5000` (voir [socle d’exécution](docs/runtime.md)). Le déploiement complet Compose/Swarm est porté par [cinevault-infra-report](https://github.com/HyMathew/cinevault-infra-report) : réseau interne privé Web ↔ API, secrets montés hors dépôt (`SECRET_KEY_FILE`, `CLIENT_CONTEXT_KEY_FILE`), horloges synchronisées (±30 s), terminaison TLS avec `COOKIE_SECURE=true` et référence d’image par digest immuable (`@sha256:...`). Ce dépôt ne revendique aucun déploiement Swarm validé à distance sans preuve d’exécution rattachée.
- **Démonstration académique**. Le service Web vise le laboratoire RemoteLabz. La joignabilité pour un évaluateur dépend de son accès OpenVPN et du routage autorisé par le laboratoire. Les procédures et les reçus de déploiement sont dans le [dépôt d’infrastructure](https://github.com/HyMathew/cinevault-infra-report).

## Exercices RT0705

Les trois exercices du sujet restent disponibles dans le mode pédagogique par défaut :

- **A** : `GET /page-simple`, route [app/routes.py](app/routes.py), template [app/templates/simple.html](app/templates/simple.html).
- **B** : `GET` et `POST /films/nouveau`, validation [app/forms.py](app/forms.py), templates [app/templates/form.html](app/templates/form.html) et [app/templates/detail.html](app/templates/detail.html) ; le traitement transmet les données à l’API.
- **C** : `GET /films/<id>`, client [app/api_client.py](app/api_client.py), template [app/templates/detail.html](app/templates/detail.html). Les données viennent du fichier JSON **via l’API** ; le serveur web n’accède pas au fichier.

[tests/test_exercices_pedagogiques.py](tests/test_exercices_pedagogiques.py) teste séparément les trois rendus avec un client API simulé pour B et C. Une vérification interservices avec fichier réel doit être exécutée avec les deux services ; les anciens journaux privés de développement ne sont pas inclus dans ce dépôt et ne constituent pas une preuve publique. Les données des tests sont fictives. Le déploiement complet nécessite aussi le dépôt d’infrastructure CineVault ([cinevault-infra-report](https://github.com/HyMathew/cinevault-infra-report)), qui fournit les configurations Compose et Swarm.

## Qualité, CI et documentation

Les environnements de qualité ([requirements-quality.txt](requirements-quality.txt)) et de test ([requirements-dev.txt](requirements-dev.txt)) doivent être installés dans deux environnements virtuels Python 3.13 distincts.

Dans l’environnement de qualité :

```bash
python -m ruff check .
python -m ruff format --check .
python scripts/check_docs.py
python scripts/audit_dependencies.py
python scripts/check_lock.py requirements-quality.txt
python -m pip check
```

Dans l’environnement de test :

```bash
python scripts/check_lock.py requirements.txt requirements-dev.txt
python -m pip check
python -m pytest -q --junitxml=reports/tests.xml
```

Audit local d’image Docker (build, UID non nul, `HEALTHCHECK` legacy et scan Grype sans avis ignoré) :

```bash
python scripts/check_image.py --image cinevault-web:local-audit
```

Voir les [commandes, contrôles et limites](docs/quality.md) et le [socle d’exécution spécialisé et ses limites de reconstruction](docs/runtime.md). Les configurations de CI ne constituent pas une preuve d’exécution distante ; aucun badge de succès n’est ajouté avant un résultat GitHub réel.

### Index de la documentation locale

- Architecture et design : [architecture Web/API](docs/architecture.md), [DESIGN.md](DESIGN.md), [système visuel](docs/design/DESIGN_SYSTEM.md), [Studio](docs/design/FINAL_CUT_STUDIO.md), [mouvement The Final Cut](docs/design/FINAL_CUT_MOTION_SYSTEM.md)
- Parcours fonctionnels : [comptes et transmission de l’identité](docs/accounts.md), [catalogue membre et navigation contextuelle](docs/member-presentation.md), [parcours personnels](docs/workspace-presentation.md), [collections privées](docs/collections.md), [prêts et retours](docs/loans.md), [réservations](docs/reservations.md), [reprise des demandes après un résultat incertain](docs/lending-recovery.md), [import/export](docs/transfer.md), [tableau de bord et découverte](docs/insights.md), [recherche externe et affiches](docs/metadata.md)
- Sécurité, qualité et runtime : [contexte réseau du visiteur](docs/client-context.md), [commandes, contrôles et limites](docs/quality.md), [socle d’exécution](docs/runtime.md)

## Licence et ressources

Le code original et sa documentation sont sous [licence MIT](LICENSE). Les dépendances tierces et les médias référencés conservent leurs propres licences. `concept.png` est une maquette générée pour la conception, avec des contenus fictifs ; ses données ne sont pas chargées dans l’application et elle n’est pas présentée comme une capture de fonctionnement. Les affiches externes, lorsqu’elles sont activées, affichent leur provenance et leurs conditions séparément ; ces mentions de source ne constituent pas une garantie juridique universelle.

### Licences frontend

Le code CineVault conserve sa licence MIT. Les dépendances tierces gardent leurs conditions : [D3 ISC et notices](app/static/vendor/D3-LICENSE.txt), [notices complémentaires D3](app/static/vendor/D3-THIRD-PARTY-LICENSES.txt), [GSAP](app/static/vendor/GSAP-NOTICE.txt) et ZXing (notices dans `app/static/vendor/`).
