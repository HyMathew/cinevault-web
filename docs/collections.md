# Collections personnelles

Le mode Enterprise ajoute `app/personal.py`, `personal_collection.html` et `personal_entry_form.html`.

| URL | Opération |
|---|---|
| GET `/ma-collection` | Liste privée, filtre type/nom, pagination ; appelle `GET /api/v1/collections` avec bearer |
| GET/POST `/ma-collection/ajouter?film_id=<id>` | Sélection d'un film public, type, nom de liste et supports ; `POST /api/v1/collections` |
| GET/POST `/ma-collection/<id>/modifier` | Lecture de sa propre entrée puis `PUT` des attributs autorisés, If-Match |
| POST `/ma-collection/<id>/retirer` | `DELETE` avec If-Match, sans supprimer l'œuvre du catalogue commun |

L'utilisateur doit être connecté ; un membre peut utiliser ces pages sans rôle de gestion. La propriété reste vérifiée côté API, y compris pour un administrateur. Le navigateur ne transmet aucun `owner_id`. Les noms de liste et titres sont échappés ; les réponses utilisent `no-store`, les POST exigent CSRF, les conflits conservent les champs saisis. Les supports personnels ne modifient jamais les exemplaires partagés.

Cinq types : possédés, favoris, vus, à voir et listes personnalisées. Les noms de liste ne sont utilisables que pour le dernier type ; les supports sont réservés aux films possédés. Les données jointes des films sont renvoyées par la même réponse API de liste, afin d'éviter une requête par entrée.

## The Vault

L’étagère et la liste partagent les mêmes entrées. L’étagère adapte sa grille au nombre de cartes affichées. Les affiches y apparaissent une fois, dans les cartes elles-mêmes. Les liens vers le film et ses éditions restent directs. La modification d’une entrée compatible est visible sur la carte. Le formulaire de retrait reste replié avec sa protection CSRF et sa version.

Le bouton « Boîtier » est proposé pour les entrées avec au moins un support physique déclaré. Le dialogue facultatif présente un recto avec l’affiche locale disponible ou une initiale, une tranche et une fiche éditoriale. Le même dialogue sert chaque carte. Échap et « Fermer » rendent le focus au bouton. Les utilisateurs qui réduisent les mouvements sélectionnent les mêmes faces sans rotation animée.

Le dialogue reprend les données déjà affichées par la collection. L’affiche, lorsqu’elle est disponible sur le même site, est reprise à l’ouverture. Les informations officielles d’édition et la disponibilité des exemplaires restent sur la fiche du catalogue. Sans JavaScript, les liens, le filtrage, la pagination et les formulaires restent utilisables.
