# Contrats de sécurité livraison — Fiche de preuves web

- **Projet** : CineVault Magnum Opus (`web`)
- **Jalons cibles** : gel produit le 7 décembre 2026, remise le 10 décembre 2026
- **Worktree isolé** : `b92c7fa2fa7093903d7c9cffcfd5cfe3e8e40a29`
- **Périmètre** : contrôles défensifs uniquement sur la couche de présentation Flask/Jinja via `test_client`, sans modification de code applicatif.
- **Suite ajoutée** : [test_delivery_security_contracts.py](../../tests/test_delivery_security_contracts.py)
- **Statut d’exécution** : **non exécuté dans cette session** (aucun terminal utilisé). Les commandes ci-dessous sont fournies pour exécution, arbitrage et intégration par Codex.

## 1. Commandes de vérification

Conformément à [docs/quality.md](../quality.md), les environnements de test et de qualité restent séparés.

Dans l’environnement de test (`requirements-dev.txt`) :

```text
python -m pytest -q tests/test_delivery_security_contracts.py
python -m pytest -q
```

Dans l’environnement de qualité (`requirements-quality.txt`) :

```text
python -m ruff check tests/test_delivery_security_contracts.py
python -m ruff format --check tests/test_delivery_security_contracts.py
python scripts/check_docs.py
```

## 2. Identification des écarts par rapport aux tests existants

Les contrats ajoutés réutilisent la fixture `accounts` et les helpers existants de [test_accounts.py](../../tests/test_accounts.py), [test_enterprise_catalogue.py](../../tests/test_enterprise_catalogue.py) et [test_inventory_scan.py](../../tests/test_inventory_scan.py), en ciblant uniquement les lacunes vérifiées dans le code :

| Garantie | Couverture déjà présente | Lacune précise comblée |
|---|---|---|
| Rôles visiteur / membre / gestionnaire (lecture inventaire et scan) | `GET /inventaire/identifier` (visiteur, membre, gestionnaire), `GET /inventaire/exemplaires/<id>/etiquette` (visiteur), `GET /films?view=manage` (visiteur, membre, gestionnaire), `return_to=/films?view=manage` sur la fiche (visiteur et gestionnaire) dans [test_inventory_scan.py](../../tests/test_inventory_scan.py) et [test_member_presentation.py](../../tests/test_member_presentation.py). | Accès visiteur et membre sur `GET /inventaire/exemplaires/<id>/identifier`, `GET /inventaire/exemplaires/<id>/etiquette` (membre), `GET /inventaire/exemplaires/<id>/etiquette/qr` et `POST /inventaire/identifier` avec jeton CSRF valide ; accès gestionnaire sur `GET /inventaire/exemplaires/<id>/identifier` ; repli membre sur `/films/<id>?return_to=/films?view=manage...` sans appel à `api.inventory_work`. |
| Contrôle CSRF (jeton absent ou périmé) | Absence de CSRF sur comptes, `/ma-collection/listes`, réservations, `/transfert`, `/inventaire/identifier` et mode legacy ; rotation après connexion testée uniquement sur `/deconnexion` dans [test_accounts.py](../../tests/test_accounts.py). | Jeton absent et jeton périmé après rotation de connexion sur les mutations métier Enterprise (prêts, collection, édition film/exemplaire, scan POST, retour prêt, administration) ; invalidation du jeton CSRF précédent après changement de mot de passe (`clear_auth` / `session.clear()`) même si un cookie d’authentification valide est représenté. |
| CSP styles autorisés et absence de permissions globales nouvelles | Vérification ponctuelle de `frame-ancestors 'none'` ([test_accounts.py](../../tests/test_accounts.py)) et absence de `unsafe-inline` sur une fiche ([test_enterprise_catalogue.py](../../tests/test_enterprise_catalogue.py)). Aucun contrôle sur le hash SHA-256 de transition ni sur `Permissions-Policy`. | Correspondance exacte entre l’unique `<style>` rendu sur `/films` et `/films/<id>` (mode Enterprise) et le hash `'sha256-...'` dans `style-src` ; stricte égalité à la CSP de base sans `style-src` ni `<style>` sur les autres routes Enterprise et sur `/films` / `/films/<id>` en mode legacy ; absence globale de `Permissions-Policy`, limité uniquement à `scan.identify` et `scan.inspect_copy` (`camera=(self), microphone=()`). |
| Confidentialité des données de membre | `Cache-Control: no-store` et absence du bearer sur `/profil`, `/ma-collection`, `/emprunts`, `/reservations`, `/mon-espace`, `/decouvrir` ; expiration 401 sur `/profil`. | `Cache-Control: no-store`, absence du bearer et isolement `scope="mine"` sur les routes partagées (`/`, `/films`, `/films/<id>`, `/explorer`, `/seance`) en session membre ; absence de fuite des messages d’erreur API internes sur page d’erreur `503` ; rejet local d’un cookie `cinevault_auth` mal formé sans appel `api.me`, avec purge sécurisée (`Max-Age=0`, `HttpOnly`, `SameSite=Lax`, `Secure`) et invalidation de la session CSRF. |

## 3. Matrice détaillée : ce que chaque assertion établit et laisse ouvert

### 3.1 Rôles visiteur / membre / gestionnaire aux entrées de lecture et de scan

Sources applicatives contrôlées : [app/scan.py](../../app/scan.py), [app/routes.py](../../app/routes.py), [app/accounts.py](../../app/accounts.py).

- **`test_scan_endpoints_enforce_role_matrix_for_visitor_member_and_manager`**
  - **Établit** :
    - Un visiteur et un membre authentifié reçoivent `403` sur `GET /inventaire/exemplaires/<copy>/identifier`, `GET /inventaire/exemplaires/<copy>/etiquette`, `GET /inventaire/exemplaires/<copy>/etiquette/qr`, ainsi que sur `POST /inventaire/identifier` même muni d’un jeton CSRF de session valide.
    - Aucun appel `api.inventory_lookup` n’est déclenché pour les rôles non autorisés.
    - Un gestionnaire accède en `200` à `GET /inventaire/exemplaires/<copy>/identifier` avec `Cache-Control: no-store`, `Permissions-Policy: camera=(self), microphone=()`, le rendu de l’exemplaire attendu, l’absence du bearer dans le HTML et un seul appel `api.inventory_lookup(TOKEN, COPY)`.
  - **Laisse ouvert** :
    - Le contrôle d’autorisation réel côté API (`GET /api/v1/inventory/lookup`) si un jeton de membre lui est présenté directement sans passer par le service web.
    - Le rôle `admin` sur ces mêmes entrées (couvert indirectement sur les en-têtes dans le test `Permissions-Policy`, pas en matrice 403/200 séparée) et les variantes d’état `damaged` ou `on_loan` sur `inspect_copy`.
    - L’exécution réelle du script caméra (`inventory-camera.js`) et de `zxing-browser` dans un navigateur.

- **`test_detail_inventory_read_entry_enforces_visitor_member_manager_boundary`**
  - **Établit** :
    - Avec `return_to=/films?view=manage&year=2024`, un visiteur comme un membre authentifié restent dans `member-context`, sont ramenés vers `/films`, ne voient aucun lien de modification ou d’inspection de copie, ne déclenchent jamais `api.inventory_work`, et passent uniquement par `api.get("film-id", include_related=True)`.
    - Un visiteur ne déclenche aucun appel `api.me`.
    - Un gestionnaire bascule en `management-context`, conserve le lien de retour inventaire filtré, voit le lien d’inspection de copie, reçoit `Cache-Control: no-store` et sollicite `api.inventory_work(TOKEN, "film-id")` sans appeler `api.get`.
  - **Laisse ouvert** :
    - Le refus côté API de `/api/v1/inventory/movies/<id>` pour un jeton non gestionnaire.
    - La présence de liens de gestion sur d’autres gabarits hors fiche film (`enterprise_detail.html` / `_edition_inventory.html`).

### 3.2 Contrôle CSRF des mutations légitimes avec jeton absent ou périmé

Sources applicatives contrôlées : [app/__init__.py](../../app/__init__.py) (`verify_csrf`), [app/accounts.py](../../app/accounts.py) (`login`, `clear_auth`, `password`).

- **`test_enterprise_mutations_reject_missing_and_login_rotated_csrf_tokens`**
  - **Établit** :
    - La connexion réussie (`POST /connexion`) renouvelle la session CSRF (`fresh_token != stale_token`).
    - Neuf routes POST légitimes Enterprise (emprunt, annulation de prêt, ajout/retrait collection, modification de film, suppression d’exemplaire, identification scan, enregistrement de retour, mise à jour utilisateur admin) renvoient `400` lorsque `csrf_token` est absent ou lorsque le jeton pré-connexion périmé est soumis, sans aucun appel aux méthodes API correspondantes (`request_loan`, `loan_action`, `create_entry`, `delete_entry`, `update`, `delete_copy`, `inventory_lookup`, `update_user`).
    - Avec le jeton CSRF courant de la session, la mutation légitime `POST /films/film-id/emprunter` aboutit en `303` et appelle `api.request_loan` avec le jeton bearer et la clé d’opération attendus.
  - **Laisse ouvert** :
    - Les méthodes HTTP `PUT`/`PATCH`/`DELETE` (non exposées directement par les formulaires HTML) et les routes POST déjà couvertes ailleurs (`/transfert`, `/ma-collection/listes`, `/films/<id>/reserver`, `/reservations/<id>/annuler`, `/deconnexion`).
    - Le comportement réel des cookies `SameSite=Lax` et la protection contre la fixation de session en contexte navigateur / HTTPS / reverse proxy.
    - L’absence de parallélisme multi-onglets sur un navigateur réel lorsque l’utilisateur ouvre plusieurs formulaires avant de se reconnecter.

- **`test_password_change_invalidates_previous_csrf_token_even_with_valid_auth_cookie`**
  - **Établit** :
    - Un changement de mot de passe légitime (`POST /profil/mot-de-passe`) supprime le cookie `cinevault_auth` et vide la session locale.
    - Même si un cookie `cinevault_auth` valide est présenté à nouveau, l’ancien jeton CSRF est refusé en `400` aussi bien avec une session vide qu’après génération d’un nouveau jeton CSRF sur `GET /profil`, sans appeler `api.update_profile`.
    - Une soumission avec le nouveau jeton CSRF réussit en `303` et appelle `api.update_profile` une seule fois.
  - **Laisse ouvert** :
    - La révocation effective côté API des anciens jetons bearer après `PUT /api/v1/me/password` (gérée par le backend, non vérifiable avec `Mock`).

### 3.3 CSP limitée aux styles autorisés et absence de permissions globales nouvelles

Sources applicatives contrôlées : [app/__init__.py](../../app/__init__.py) (`security_headers`, `_POSTER_TRANSITION_ENDPOINTS`, `_POSTER_TRANSITION_STYLE_HASH`), [app/scan.py](../../app/scan.py) (`prevent_cache`), [app/templates/base.html](../../app/templates/base.html).

- **`test_csp_scopes_inline_style_hash_to_enterprise_catalogue_and_detail_only`**
  - **Établit** :
    - En mode Enterprise, `/films` et `/films/<id>` en vue publique/membre contiennent exactement un bloc `<style>...</style>`, dont le digest SHA-256 en base64 correspond exactement à l’unique directive ajoutée `; style-src 'self' 'sha256-...'`, sans `'unsafe-inline'` ni `'unsafe-eval'`, avec `X-Content-Type-Options: nosniff` et `Referrer-Policy: same-origin`.
    - En vue gestion (`/films?view=manage`), aucun `<style>` en ligne n’est émis et la CSP reste strictement bornée à ce même hash (sans `'unsafe-inline'`).
    - Toutes les autres routes Enterprise testées (`/`, `/explorer`, `/seance`, `/connexion`, `/inscription`, `/profil`, `/inventaire/identifier`, `/inventaire/exemplaires/<copy>/etiquette`) ainsi que `/films` et `/films/<id>` en mode legacy (`ENTERPRISE_ENABLED=False`) renvoient exactement la CSP de base sans `style-src` et sans balise `<style>` dans le HTML.
  - **Laisse ouvert** :
    - L’interprétation réelle de la CSP par un moteur de navigateur (y compris les attributs `style=""`, feuilles externes, polices, scripts `defer` ou transitions `@view-transition`).
    - Les réponses d’erreur `4xx`/`5xx`, les réponses de fichiers statiques ou `/demo-media/*`, ainsi que toute surcharge éventuelle d’en-têtes par un proxy inverse en déploiement.

- **`test_permissions_policy_is_absent_globally_and_restricted_to_scanner_views`**
  - **Établit** :
    - Aucun en-tête `Permissions-Policy` global n’est émis sur les routes publiques, personnelles, de gestion, d’administration, ni sur les routes non caméra du blueprint `scan` (`/etiquette` et `/etiquette/qr`).
    - Seules les vues d’identification (`GET`/`POST /inventaire/identifier` et `GET /inventaire/exemplaires/<copy>/identifier`) émettent `Permissions-Policy: camera=(self), microphone=()`.
  - **Laisse ouvert** :
    - L’absence de politique globale par défaut (par ex. désactivation explicite d’autres API navigateur via un proxy ou en-tête global) : ce test vérifie l’absence d’extension de permissions applicatives nouvelles, pas une politique navigateur globale durcie au niveau infrastructure.
    - La réponse `403` sur les routes `scan` pour un utilisateur non autorisé (le `after_request` du blueprint `scan` s’exécutant sur l’endpoint avant le rendu d’erreur, il reste hors du contrat des vues autorisées).

### 3.4 Confidentialité des données de membre

Sources applicatives contrôlées : [app/accounts.py](../../app/accounts.py) (`load_identity`, `account_headers`, `clear_auth`), [app/routes.py](../../app/routes.py) (`detail`), [app/__init__.py](../../app/__init__.py) (`api_error`).

- **`test_member_confidentiality_headers_and_scope_isolation_on_shared_pages`**
  - **Établit** :
    - Un visiteur anonyme sur les routes partagées (`/`, `/films`, `/films/<id>`, `/explorer`, `/seance`) ne voit aucune identité de membre ni action personnelle, et ne déclenche aucun appel `api.me`, `api.loans`, `api.reservations` ou `api.collections`.
    - Un membre authentifié sur ces mêmes routes partagées reçoit systématiquement `Cache-Control: no-store`, ne reçoit jamais son jeton bearer dans le corps HTML, et ne déclenche sur `/films/<id>` que des lectures personnelles `scope="mine"` (jamais `api.inventory_work`).
    - En cas d’`APIError(503, ...)` contenant un diagnostic interne et un jeton, la page d’erreur rendue sur `/ma-collection` conserve `Cache-Control: no-store` et ne reflète ni le texte d’exception ni le jeton.
  - **Laisse ouvert** :
    - L’absence de `Cache-Control: no-store` sur une redirection `303` anonyme vers `/connexion` depuis les routes `insights` (`/mon-espace`, `/decouvrir`, qui ne définissent pas de `after_request` propre lorsque `g.user` et `token()` sont vides).
    - L’isolement effectif des données entre deux membres côté API/base de données et la purge du cache navigateur après déconnexion.
    - Les journaux applicatifs (`app.logger`) et la télémétrie en production.

- **`test_malformed_auth_cookie_clears_cookie_and_session_without_querying_api`**
  - **Établit** :
    - Un cookie `cinevault_auth` non conforme à `TOKEN_PATTERN` (`"invalid-token"`) est rejeté localement avant tout appel `api.me`, redirige `GET /profil` en `303` vers `/connexion` avec `Cache-Control: no-store`, émet un `Set-Cookie` de suppression portant `Max-Age=0`, `HttpOnly`, `SameSite=Lax` et `Secure`, et vide la session locale en invalidant tout jeton CSRF antérieur (`400` sur réutilisation).
  - **Laisse ouvert** :
    - Le cas d’un cookie syntaxiquement conforme à `TOKEN_PATTERN` mais révoqué ou inconnu (rejeté par `api.me` en `401`, déjà couvert dans [test_accounts.py](../../tests/test_accounts.py)).
    - La configuration réelle `COOKIE_SECURE=true` et le transport TLS en environnement de déploiement (la fixture `accounts` force `SESSION_COOKIE_SECURE=True` en test).

## 4. Limites globales avant gel et remise

1. **Isolation du service web** : tous les tests de [test_delivery_security_contracts.py](../../tests/test_delivery_security_contracts.py) reposent sur un client API `Mock` ; ils ne démontrent pas l’application des permissions, la révocation des jetons ou l’isolation MongoDB côté API (voir aussi [docs/accounts.md](../accounts.md)).
2. **Absence de navigateur et d’infrastructure** : l’application réelle de la CSP, de `Permissions-Policy`, des attributs de cookie `Secure`/`SameSite`, de TLS et de la configuration Compose/Swarm nécessite des contrôles interservices et navigateur séparés.
3. **Preuve d’exécution à produire** : ces assertions n’ont pas été exécutées ici ; seule leur exécution effective par Codex dans l’environnement de test et de qualité constituera une preuve pour le gel du 7 décembre et la remise du 10 décembre 2026.
