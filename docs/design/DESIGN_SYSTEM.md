# Système visuel CineVault

## Magnum Opus

- En Lecture, les repères de l’Atlas, les collections et l’affiche gardent la palette publique. Le texte du compte ou du support reste lisible à côté du visuel.
- En Studio, le registre compact présente l’œuvre et ses accès aux éditions. Dans le détail, l’état matériel, la circulation et la disponibilité restent trois informations distinctes. Le retour depuis une copie conserve le filtre et la page d’origine.
- Dans l’espace membre, les échéances se lisent par ordre chronologique. Les libellés précisent le type d’opération et les données appartiennent au compte connecté.
- La [galerie](components.html) reprend les feuilles de style de l’application dans les deux contextes. Le filtre et le détail proposent des données fictives, un chargement annulable et une reprise après erreur. Le message de statut reste en dehors de la zone de contenu occupée. Le focus ne se déplace qu’au moment où le bouton actif disparaît.

## The Final Cut

- Le diptyque Spotlight sépare l’œuvre et sa notice. Réduire la hauteur du plan sur mobile et laisser les deux liens d’action rejoindre la rangée suivante si nécessaire.
- La couleur extraite reste limitée au fond et aux repères éditoriaux, avec couleurs d’état communes. L’identité du média et l’échelle de couleur sont vérifiées hors ligne.
- L’Atlas indique la quantité par texte et par mesure. Les périodes absentes restent présentes sans contrôle inactif. Les résultats et leurs liens restent lisibles sans script.
- Le Vault distingue les supports déclarés des exemplaires de la vidéothèque. Les actions utiles apparaissent près du film, avec un boîtier optionnel et une description de chaque face.
- Le Studio sépare les files de travail et la vue de l’inventaire. Les retards sont présentés à l’intérieur des prêts actifs. Les nombres et libellés donnent la même information que la jauge.

[Mouvement The Final Cut](FINAL_CUT_MOTION_SYSTEM.md) · [Studio](FINAL_CUT_STUDIO.md) · [Registre](../quality/FINAL_CUT_SKILLS_REGISTER.md)

## Évolution Director’s Cut

- `directors-cut.css` porte le cartouche sur pellicule et sa commande manuelle, la frise par décennies et les étiquettes des supports.
- `directors-collector.css` présente une couverture composée et les boîtiers. Les couleurs et libellés DVD, Blu-ray et VHS décrivent les supports déclarés dans l’entrée de collection.
- `directors-operations.css` aligne identité, rôle, statut et action dans l’annuaire. À faible largeur, les libellés sont visibles dans chaque compte.
- `directors-transition.css` et `directors-transition.js` partagent l’image d’une affiche entre catalogue et fiche sur les navigateurs compatibles. [Système de mouvement](MOTION_SYSTEM.md)

Le cartouche utilise un fond chocolat `#1b1316`, une encre ivoire `#fff1e1` et des repères de sélection cuivre `#ffac79`. Les états métier gardent les couleurs du socle. Le titre condensé reste distinct du corps de texte.

Les règles publiques se trouvent dans `app/static/overdrive.css`. Les surfaces de gestion chargent ensuite `app/static/overdrive-management.css`. Les feuilles précédentes continuent à fournir le socle natif et la présentation académique.

| Usage | Variable | Public |
| --- | --- | --- |
| Fond de page | `--bg` | `#0e1723` |
| Surface des contrôles | `--surface` | `#1a293b` |
| Texte et titrage | `--text` | `#f7f2ea` |
| Métadonnées | `--muted` | `#c0cede` |
| Action et focus | `--accent` | `#d7eea7` |
| Limite du contrôle | `--control-border` | `#778ba1` |
| Disponibilité | `--success` | `#b7deb9` |
| Retrait et erreurs | `--danger` | `#ffcbc4` |

La gestion attribue les mêmes rôles à une palette claire. Garder le fond du rail et son texte liés à la palette inverse. Le vert de l’action en gestion a sa propre valeur de contraste. Un état courant porte `aria-current` et un contraste visuel. Les chiffres des tables restent tabulaires.

## Composants

| Composant | Règle de présentation |
| --- | --- |
| Cadre et cartouche d’accueil | Photogramme prioritaire dans un cadre réservé. Le titre et les liens gardent leur propre fond stable. |
| Poster et notice | Cadre 2:3, variante responsive, image contenue. Le lien sur le titre couvre la carte dans la grille. |
| Rail | Liste défilable au toucher et au clavier, avec un cadre de focus. Les titres restent lisibles à l’arrêt. |
| Disponibilité | Quantité réelle, lecture textuelle et traitement distinct du nombre total d’exemplaires. |
| Filtres et présentation | Un formulaire GET, filtres secondaires natifs et deux liens de présentation. Le tri garde son étiquette. |
| Palette | Dialogue natif, miniatures facultatives et accès rapides selon le rôle. Clavier, Échap et lien de secours. |
| Fiche | Photogramme, affiche, cartouche, synopsis et distribution distincts. Le prêt est une action visible. |
| Bibliothèque | Affiche de l’œuvre, catégorie, filtres et opérations de collection. Les emprunts et réservations restent des destinations. |
| Gestion | Rail, titres compacts, table native ou liste réorganisée, champs et événements de confirmation lisibles. |
| État vide | Explication liée à la requête ou au fonds et action réversible pour reprendre. |
| Notifications | Statut textuel près de l’opération. Le serveur rend la confirmation, le refus ou l’incertitude. |

Les commandes principales du catalogue et des formulaires ont une hauteur cible de 44 px. Les petits liens inclus dans des blocs plus grands conservent l’espacement et un focus. Les compositions passent à deux colonnes d’affiches sous 700 px, avec reflow des titres et des contrôles à 320 px. Vérifier aussi zoom, clavier, mode sans JavaScript et mouvement réduit sur le produit réel.

[Exemples locaux](components.html)

## Primitives Final Craft

| Contrôle | Fonction et états |
| --- | --- |
| Bouton | Le primaire porte l’action de la tâche. Le secondaire utilise la surface locale. L’appui déplace le bouton d’un pixel lorsque le mouvement est autorisé. Le focus est un trait de deux pixels avec un décalage visible. |
| Compte et navigation | Le bouton suit le contexte. Dans le Studio, il reste sous les destinations du rail sur écran large. Sur écran étroit, le panneau s’ancre à l’en-tête et sa liste défile lorsque le contenu dépasse la hauteur disponible. |
| Crédits | Un pictogramme annonce l’attribution. L’état ouvert groupe le support, l’auteur, la source, la licence et la transformation. Le Spotlight laisse une réserve entre le bouton principal et l’anneau de focus. |
| Recherche globale | La progression, l’absence de résultat et l’indisponibilité accompagnent le texte annoncé. L’indication de parcours par flèche n’apparaît que lorsque des suggestions existent. |
| Champs et sélecteurs | Même rayon et focus que les commandes, chevron issu de la palette locale, fenêtre de sélection et clavier natifs. Les couleurs forcées rétablissent le chevron du navigateur. |
| Fichier et divulgation | Bouton natif de sélection avec cible de 44 px et surface assortie. Les volets de filtres, d’aide au CSV et de collection partagent un chevron ouvert/fermé. |
| Opération en attente | Les formulaires marqués occupés gardent leur libellé et portent un indicateur visuel à côté de l’action. L’indicateur reste statique lorsque le mouvement est réduit. |

Le menu et les crédits utilisent le balisage de divulgation natif. Le menu garde son accès clavier en cas d’absence de JavaScript. Le petit module de navigation assure la fermeture à la sortie du focus et par Échap, avec restitution du focus dans ce dernier cas. Le mouvement d’ouverture est limité à 150 ms et disparaît sous réduction du mouvement. Les couleurs forcées utilisent les couleurs système pour conserver les indices d’état.
