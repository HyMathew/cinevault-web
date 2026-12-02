# Chronologie relationnelle de l’Atlas

## Valeur observable

Sur la vue pivot de l’Atlas (`/explorer?pivot=...`), la liste « De film en film » explique le lien partagé mais ne rend pas l’écart d’années immédiatement lisible. Le panneau natif optionnel `<details>` / `<summary>` « Situer les films dans le temps » ([_atlas_network.html](../../app/templates/_atlas_network.html)) complète la liste sans la remplacer :

- **Repère proportionné** : échelle D3 linéaire (`d3.scaleLinear`) en années entières (`d3.format("d")`), avec jointures indexées par identifiant de carte (`data-chronology-key`), sans moteur de force ni boucle d’animation. Les graduations garantissent toujours l’année du pivot (mise en évidence) et au moins une autre année explicite, avec un espacement minimal sans chevauchement.
- **Distinction sans couleur seule** : repère de départ en losange (`◆`) sur ligne verticale pointillée, films plus anciens en carré (`■`) à gauche (`−N ans`), films sortis la même année en cercle à double anneau (`◎`) alignés sur l’axe du pivot (exemple de référence : deux Chaplin de 1916 reliés par interprète), films plus récents en rond (`●`) à droite (`+N ans`). Les pastilles de légende HTML reprennent les mêmes formes.
- **Placement lisible et sans recouvrement** : le titre du pivot dispose de sa propre bande dédiée au-dessus des pistes, les libellés voisins sont placés dans les zones dégagées, avec une marge latérale réservée lorsque le corpus est peu dense après contrôle géométrique contre la règle verticale, tous les traits horizontaux, tous les marqueurs et les autres titres, doublé d’une vérification `getBBox()` après rendu. Sur largeur étroite et données denses (320–390 px, plus de 4 voisins datés), les titres voisins sont volontairement omis du SVG au profit de repères espacés, d’une zone dédiée de libellé actif indépendante des traits (`[data-chronology-readout]`) et d’une légende explicite des points sans libellé (`[data-chronology-caption]`).
- **Lien direct avec la liste et clavier stable** : source de vérité unique dans le DOM Jinja déjà rendu (aucune requête API supplémentaire, aucun recalcul de parenté), navigation clavier par `Tab` puis `←` / `→` / `Home` / `End` et `Entrée` vers la carte correspondante dans la liste, respect de `prefers-reduced-motion`. Le survol souris ne déplace jamais la sélection active ni la lecture clavier.

## Limites connues

- **Périmètre de page** : la chronologie reflète exactement les voisins déjà affichés sur la page courante de l’Atlas (si `overview_complete` est faux, la mention existante reste affichée au-dessus du panneau).
- **Libellés sur fortes densités** : lorsque tous les titres ne tiennent pas sans collision sur la largeur disponible (notamment à 320 px / 390 px), seul le film de départ ou un sous-ensemble dégagé est libellé dans le SVG ; la légende sous le graphique précise explicitement la proportion de points libellés et la légende HTML les formes des repères, tandis que la zone active dédiée affiche le titre complet du point sélectionné et que la liste complète reste dessous.
- **Dates manquantes ou zéro voisin** : les films sans année entière ne sont jamais projetés sur l’axe (mention explicite hors axe), et si aucun voisin daté ne peut être comparé, D3 n’est pas chargé.
- **Repli sans JS ou échec D3** : le résumé temporel calculé par Jinja (amplitude et compteurs plus anciens / même année / plus récents) et l’ensemble des liens Jinja restent disponibles ; un message textuel visible prend le relais si `atlas-d3-7.9.2.min.js` est indisponible.

## Budget client et mesure reproductible

Bibliothèque locale : [atlas-d3-7.9.2.min.js](../../app/static/vendor/atlas-d3-7.9.2.min.js) (D3 7.9.2, licence [ISC](../../app/static/vendor/D3-LICENSE.txt), [notices de dépendances](../../app/static/vendor/D3-THIRD-PARTY-LICENSES.txt), provenance [ATLAS_D3_PROVENANCE.json](ATLAS_D3_PROVENANCE.json), octets vendor inchangés). Aucun style inline, aucun `eval`, aucune injection HTML, aucun CDN ; CSP existante inchangée.

| Actif | Brut (LF) | Gzip (`mtime=0`, LF) | Chargement |
| --- | ---: | ---: | --- |
| `app/static/vendor/atlas-d3-7.9.2.min.js` | 280 622 o | 92 535 o (90,37 Kio) | Au clic sur « Situer les films dans le temps » uniquement (0 o avant clic, 0 o à l’accueil et sur la frise sans pivot) |
| `app/static/atlas-chronology.js` | 25 464 o | 7 079 o (6.91 Kio) | Vue pivot `/explorer?pivot=...` uniquement |
| `app/static/atlas-chronology.css` | 6 092 o | 1 596 o (1.56 Kio) | Vue pivot `/explorer?pivot=...` uniquement |
| **Total panneau activé** | **312 178 o** | **101 210 o (98.84 Kio)** | Budget respecté (≤ 100 Kio / 102 400 o gzip) |

Commandes de vérification reproductibles (dans un environnement disposant de `requirements-dev.txt` et Playwright) :

```bash
pytest tests/test_atlas_chronology.py tests/test_enterprise_catalogue.py tests/test_delivery_security_contracts.py
python scripts/check_docs.py
python lab/antigravity/atlas-d3-chronology/verify.py
```

Banc de qualification sur la paire réelle locale (`Charlot patine` / `Edna Purviance` / `Charlot à la plage`) via [replay.py](../../lab/antigravity/atlas-chronology-visual-clarity/replay.py) :

```bash
python lab/antigravity/atlas-chronology-visual-clarity/replay.py --url http://127.0.0.1:5000 --fixture path/to/fixture.json --output reports/atlas-chronology-visual-clarity --browser chromium
python lab/antigravity/atlas-chronology-visual-clarity/replay.py --url http://127.0.0.1:5000 --fixture path/to/fixture.json --output reports/atlas-chronology-visual-clarity --browser firefox
```

Ce banc vérifie sur le jeu réel local : zéro chargement sur `/` et `/explorer`, chargement D3 unique au clic, préservation intégrale de la liste HTML, correspondance exacte entre les années lues du DOM et la géométrie D3, absence de recouvrement des graduations et des libellés réellement visibles à 320 / 390 / 1440 px avec captures, navigation `Tab` / flèches / `Entrée` sans déplacement au survol, mouvement réduit, absence de JavaScript, échec de chargement de D3, zéro requête cross-origin et zéro mutation HTTP.

## Preuves de qualification

Le candidat de revue `6c2837ad3dfc192c6fd6152eff1c78272d7aad6b` a été rejoué sur le corpus local de 62 œuvres (API `95b49ded7e815fbb093fded0e5c4b8b47b9069a5`) en Chromium et Firefox, à 320, 390 et 1440 px. Les deux moteurs ont validé le clavier réel, les collisions géométriques, le repli sans JS et le chargement défaillant de D3. La liste textuelle est inchangée. Les données ont conservé leur empreinte avant/après. Le corpus synthétique dense et le cas de deux œuvres de même année ont également été rejoués. La lecture humaine de l'Atlas reste à confirmer.
