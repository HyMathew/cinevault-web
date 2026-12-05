![CineVault Auteur Edition — interface de vidéothèque sur ordinateur et mobile](docs/flagship/banner.png)

# CineVault Web

**Explorer le cinéma, organiser ses collections et gérer la circulation des œuvres.** Service de présentation Flask/Jinja de CineVault, réalisé dans le cadre du module RT0705, Master Réseaux et Télécommunications.

[Portail documentaire](https://hymathew.github.io/cinevault-infra-report/) · [Dépôt API](https://github.com/HyMathew/cinevault-api) · [Infrastructure](https://github.com/HyMathew/cinevault-infra-report) · [Reproduire le projet](#démarrage-local)

<!-- DELIVERY:START -->

- **Livraison en service** — [RC3](https://github.com/HyMathew/cinevault-web/releases/tag/v2.1.0-rt0705.rc3) · [API](https://github.com/HyMathew/cinevault-api/releases/tag/v2.1.0-rt0705.rc3) · [Infrastructure](https://github.com/HyMathew/cinevault-infra-report/releases/tag/v2.1.0-rt0705.rc3) · [Manifeste](https://github.com/HyMathew/cinevault-infra-report/releases/download/v2.1.0-rt0705.rc3/delivery-manifest.json)
- **Candidat RC4 Auteur** — [`af94160`](https://github.com/HyMathew/cinevault-web/tree/af94160b8faa03cbdecd89212e0570609e1d9253) — présentation approuvée, qualification CI réussie, promotion opérationnelle en attente
- **CI du candidat** — [Tests, image, scan et provenance](https://github.com/HyMathew/cinevault-web/actions/runs/47453410838)

<!-- DELIVERY:END -->

La branche par défaut reste la vitrine documentaire du socle historique [v1.0.0](https://github.com/HyMathew/cinevault-web/releases/tag/v1.0.0). Les sources de l’édition Auteur et les instructions de reproduction sont rattachées ci-dessous à leurs révisions exactes. L’accès à RemoteLabz depuis le poste de l’évaluateur dépend de ses droits et du routage OpenVPN.

[Crédits des visuels d’Auteur](docs/flagship/CREDITS.md)

## Une vidéothèque, trois espaces

![Galerie du catalogue avec la table lumineuse et les filtres](docs/flagship/galerie.jpg)

**Découvrir.** L’accueil Spotlight met les œuvres en scène dans une salle de projection. La galerie d'affiches alterne les films en lumière et les fiches détaillées, tout en conservant les filtres et l’affichage en liste. Atlas relie les films à travers les crédits et les époques, tandis que Séance propose une sélection.

![Atlas — départ Charlot patine et chemin chronologique par interprète](docs/flagship/atlas.jpg)

**Collectionner.** L'espace membre rassemble les œuvres possédées, les favoris, les listes personnelles et les éditions physiques. Dans Vault, le boîtier tourne au glisser et reste pilotable au clavier. Emprunts, réservations et suivi des disponibilités restent synchronisés avec l'API.

![Vault — visualisation de l'édition physique avec commandes recto, tranche et dos](docs/flagship/vault.jpg)

[Voir le boîtier au glisser (WebM, 3,4 s)](docs/flagship/boitier.webm)

**Gérer.** Studio offre aux gestionnaires des vues de circulation, d'inventaire et de statistiques, et aux administrateurs les fonctions autorisées de gestion des comptes. Les rôles et transitions métier sont vérifiés dans l'API.

![Studio — tableau de bord des prêts et du fonds physique](docs/flagship/studio.jpg)

Les visuels proviennent du banc local Auteur avec 62 œuvres de démonstration. Aucune donnée de production ni compte évaluateur réel n'y figure. Les captures [desktop](docs/flagship/accueil.jpg) et [mobile](docs/flagship/accueil-mobile.jpg), ainsi que [les crédits des médias](docs/flagship/CREDITS.md) et [leurs empreintes](docs/flagship/capture-provenance.json), permettent d’identifier cette démonstration.

## Une architecture de présentation indépendante

```mermaid
flowchart LR
  B["Navigateur"] -->|"HTML / HTTPS"| W["Web · Flask + Jinja"]
  W -->|"HTTP / JSON privé"| API["API Flask"]
  API --> S["JSON ou MongoDB"]
  style W fill:#cab7ff,color:#100d18,stroke:#cab7ff
```

Le Web n'accède jamais au fichier JSON métier ou à MongoDB. Il appelle le service API via `app/api_client.py` et sélectionne le contrat pédagogique ou Enterprise avec `ENTERPRISE_ENABLED`. La terminaison TLS de la démonstration est assurée par l'infrastructure.

| Domaine | Réalisation et référence |
| --- | --- |
| Présentation | Flask, Jinja, HTML rendu serveur et CSS responsive. [Architecture Web](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/architecture.md) |
| Creative development | Transitions de plan par masques, raccord galerie/fiche par View Transition, son synthétique opt-in, boîtier manipulable au clavier et au glisser. GSAP pour les éditions physiques, D3 pour la chronologie Atlas. [Système de design](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/design/DESIGN_SYSTEM.md), [GSAP](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/quality/EDITION_GSAP_UPSTREAM.json) et [D3](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/quality/ATLAS_D3_PROVENANCE.json) |
| Contrats | [Comptes](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/accounts.md), [collections](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/collections.md), [prêts](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/loans.md), [réservations](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/reservations.md), [import/export](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/transfer.md), [découverte](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/insights.md), [métadonnées](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/metadata.md) |
| Défense | Cookies HttpOnly et SameSite, Secure sous HTTPS, jetons CSRF, contexte client signé, validation côté interface et côté API. [Contrôles](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/quality/DELIVERY_SECURITY_CHECKS.md) |

### Mouvement et accessibilité

Les parcours publics sans JavaScript, le clavier et le tactile, les couleurs forcées à 320 px et la réduction des mouvements ont été testés pour Auteur, avec Chromium et Firefox. L’accueil, la galerie et la fiche n’ont présenté aucune violation axe lors de la revue ciblée. Ce périmètre ne vaut pas attestation de conformité WCAG complète.

Sur le banc Chromium de revue, les ressources encodées de l’accueil représentaient environ 421 Ko à 1440 px (images, scripts et styles), contre 239 Ko à 390 px. Ces mesures ne sont pas un audit de latence ni une mesure de tout le site. Les médias et la galerie restent utilisables avec des replis sans animation. [Reçu de revue expurgé](docs/flagship/browser-review.json).

## RT0705 — le socle pédagogique

Le mode par défaut réunit les trois exercices, derrière le même client HTTP et avec persistance JSON côté API.

| Exercice | Route Web | Principe |
| --- | --- | --- |
| A | `GET /page-simple` | Page HTML rendue par Jinja |
| B | `GET/POST /films/nouveau` | Formulaire et transmission du film à l'API |
| C | `GET /films/<id>` | Consultation des données persistées via l'API |

Les fonctionnalités Enterprise étendent ce socle pédagogique. Pour l'évaluation, consulter [le guide RT0705](https://github.com/HyMathew/cinevault-infra-report/blob/30f424431443ca8063c6b29f83a2885a14b0967c/docs/evaluation-rt0705.md), la [matrice des 28 exigences](https://github.com/HyMathew/cinevault-infra-report/blob/30f424431443ca8063c6b29f83a2885a14b0967c/docs/requirements/TRACEABILITY.md) et les preuves de la livraison référencée dans le manifeste.

## Démarrage local

Prérequis : Git, Docker Engine ou Docker Desktop avec Compose v2 et Python 3 pour générer une clé aléatoire. Depuis un répertoire de travail vide, utiliser le **tuple de sources Auteur** avec les dépôts frères attendus par Compose. Ces références immuables permettent d’isoler la reproduction du contenu de la branche par défaut.

```sh
git clone https://github.com/HyMathew/cinevault-web.git
git clone https://github.com/HyMathew/cinevault-api.git
git clone https://github.com/HyMathew/cinevault-infra-report.git
git -C cinevault-web checkout --detach af94160b8faa03cbdecd89212e0570609e1d9253
git -C cinevault-api checkout --detach 5208001a2f2169e394828481d640fc03e823f68c
git -C cinevault-infra-report checkout --detach 30f424431443ca8063c6b29f83a2885a14b0967c
cd cinevault-infra-report
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml up --build --wait --wait-timeout 90
```

Ouvrir [`http://127.0.0.1:8080/`](http://127.0.0.1:8080/), tester `/page-simple`, créer un film puis rouvrir sa fiche. L'API n'est pas publiée sur le poste. Le profil développeur utilise des montages de code en lecture seule. Conserver la clé de session hors Git si elle doit survivre aux redémarrages.

```sh
docker compose -f compose.yaml ps
docker compose -f compose.yaml down
```

La commande `down` conserve le volume. Pour le profil Enterprise JSON, les secrets par fichiers et l'initialisation interactive, suivre [le guide de déploiement](https://github.com/HyMathew/cinevault-infra-report/blob/30f424431443ca8063c6b29f83a2885a14b0967c/docs/deploiement.md). Les profils MongoDB et Swarm, dont la démonstration privée, ont leurs [procédures d'exploitation et limites](https://github.com/HyMathew/cinevault-infra-report/blob/30f424431443ca8063c6b29f83a2885a14b0967c/docs/deployment-profiles.md). Le corpus de médias de démonstration est optionnel et géré séparément des sources.

### Développement et configuration

Depuis le clone **Web** à la révision épinglée, créer un environnement Python 3.13 et l'activer :

```sh
python -m venv .venv
# POSIX
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Sous PowerShell, activer l’environnement par `& .venv/Scripts/Activate.ps1`. Si l'API est démarrée séparément et disponible, définir `API_URL` vers son endpoint et `SECRET_KEY` aléatoire, puis lancer `flask --app 'app:create_app()' run --port 5000`.

| Variable | Usage |
| --- | --- |
| `SECRET_KEY`, `SECRET_KEY_FILE` | Clé privée aléatoire de session, le fichier est prioritaire |
| `API_URL` | Service HTTP interne, par défaut `http://cinevault-api:8000` |
| `ENTERPRISE_ENABLED` | Activation concordante avec le backend |
| `COOKIE_SECURE=true` | Cookies sécurisés en HTTPS |
| `CLIENT_CONTEXT_KEY_FILE` | Clé partagée privée pour le contexte client signé |

La sonde Web `GET /health` est une sonde locale du processus. Il faut contrôler séparément les appels du client HTTP et les parcours interservices. En cas de mutation dont la réponse est incertaine, vérifier l'état côté API avant toute nouvelle tentative.

## Qualité, exploitation et licences

- [Tests et audit du candidat Auteur](https://github.com/HyMathew/cinevault-web/actions/runs/47453410838).
- [Dépendances, construction et contrôles](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/runtime.md) et [guide qualité](https://github.com/HyMathew/cinevault-web/blob/af94160b8faa03cbdecd89212e0570609e1d9253/docs/quality.md).
- [Sécurité et exploitation RemoteLabz](https://hymathew.github.io/cinevault-infra-report/). L'accès évaluateur reste conditionnel à son poste et à ses autorisations.
- [Licence MIT](LICENSE) pour le code et la documentation originale, [provenances et licences des médias](docs/flagship/CREDITS.md), [reproduction des visuels](docs/flagship/VISUALS.md).
