# Vault · Cue de changement d’édition (GSAP 3.15.1)

## Objectif et variante témoin

La variante témoin (version actuelle) assure déjà la rotation 3D du boîtier, la saisie tactile/pointeur, le zoom et la vue à plat. Lors d’un changement d’édition dans `#edition-case-choice`, le modèle, le titre et les repères basculent toutefois sans repère visuel de transition.

Le candidat ajoute un cue GSAP cœur bref et sobre (~285 ms) au changement d’édition dans le dialogue `#edition-case-dialog`, tout en préservant une mise à jour **synchrone (aucun délai artificiel de mise à jour)** des données métier, de l’annonce lecteur d’écran (`[data-case-status]`), du changement de face, du zoom, du glisser pointeur et du lien « Voir les exemplaires ».

### Chorégraphie retenue

Un seul `gsap.timeline()` cœur (sans plugin) coordonne deux effets courts :

1. **Calage du boîtier** sur le conteneur dédié `.edition-case-cue` (`[data-edition-cue-case]`), directionnel selon le sens de parcours dans le `<select>` (`+1` / `-1`) :
   - En mode **volume** : `y: 10 → 0`, `scale: 0.965 → 1`, `rotationY: ±9° → 0°` sur `280 ms` (`power3.out`, `force3D: true`). L’opacité n’est jamais modifiée sur `.edition-case-cue` afin de ne jamais aplatir `transform-style: preserve-3d`.
   - En mode **à plat** (lorsque le mouvement reste autorisé) : `y: 8 → 0`, `scale: 0.975 → 1` sur `240 ms` (`power3.out`, `force3D: false`, strictement 2D).
2. **Calage éditorial** sur `#edition-case-title` (`y: 4 → 0`, `opacity: 0.72 → 1`, `200 ms`, départ à `15 ms`) et sur les six rangées liées aux données d’édition dans `.edition-case-details` (`x: ±5 → 0`, `opacity: 0.78 → 1`, `180 ms`, `stagger: 16 ms`, départ à `25 ms`). La rangée statique « Œuvre » et le sélecteur focalisé `#edition-case-choice` restent immobiles.

Dès la frame 0 (`lazy: false`), la nouvelle édition est déjà présente dans le DOM et immédiatement lisible (`opacity >= 0.72`).

## Isolation, annulation et accessibilité

- **Isolation 3D / pointeur / zoom** : `.edition-case-cue` est intercalé entre `.edition-case-scale` (zoom CSS `scale`) et `.vault-object` (matrice 3D `--edition-case-angle` et calcul `DOMMatrixReadOnly` au `pointerdown`). GSAP n’écrit jamais sur `.vault-object` ni sur `.edition-case-scale`.
- **Annulation systématique et libération des styles** : `cancel()` détache la timeline active puis appelle `timeline.revert()` ; les attributs `style` vides sont retirés. Le même mécanisme sert à la fin normale, au remplacement d’édition, à la rotation, au zoom, à la préférence de mouvement, à la fermeture par Échap ou formulaire et à la sortie de page.
- **Mouvement réduit** : à l’ouverture sous `prefers-reduced-motion: reduce`, aucun script GSAP ni module de mouvement n’est chargé et aucun effet ne s’exécute. Si la préférence passe à `reduce` en plein geste, la timeline active est immédiatement tuée et nettoyée.
- **Chargement paresseux et démarrage lent / erreur** :
  - Les URLs locales proviennent de Jinja (`url_for('static', ...)`) sur `#edition-case-dialog` uniquement lorsque la fiche possède au moins deux éditions inspectables (`edition_inspection|length > 1`).
  - `edition-motion.js` et `vendor/edition-gsap-3.15.1.min.js` ne sont demandés qu’à l’ouverture du dialogue avec mouvement autorisé, et vérifiés même origine.
  - Si un premier changement d’édition survient avant la fin du chargement, il s’exécute immédiatement sans animation et n’est jamais rejoué tardivement.
  - En cas d’erreur réseau, la balise `<script>` en échec est retirée sans erreur non interceptée ; une nouvelle ouverture du dialogue permet une nouvelle tentative propre.
- **Sans JavaScript & hors Atlas** : sans JS, toute la section `#editions` (ancres, détails, comparaison, exemplaires) reste rendue et exploitable. Aucune référence ni couplage n’existe avec l’Atlas (`/explorer`).

## Coût client et budget (< 80 Kio gzip)

Mesures exactes sur les fichiers présents dans le dépôt (`gzip.compress(..., mtime=0)`) :

| Actif | Chargement | Taille brute | Taille gzip | Emplacement |
| --- | --- | ---: | ---: | --- |
| GSAP 3.15.1 cœur | À la demande (ouverture dialogue, >= 2 éditions, mouvement autorisé) | 73 357 o (71,64 Kio) | 28 448 o (27,78 Kio) | [edition-gsap-3.15.1.min.js](../../app/static/vendor/edition-gsap-3.15.1.min.js) |
| Contrôleur de cue | À la demande (parallèle à GSAP) | 1 747 o (1.71 Kio) | 675 o (0.66 Kio) | [edition-motion.js](../../app/static/edition-motion.js) |
| **Total à la demande** | **Sur interaction seulement** | **75 104 o (73.34 Kio)** | **29 123 o (28.44 Kio)** | **< 81 920 o (80 Kio gzip)** |
| Inspecteur JS (existant) | Fiche avec éditions physiques | 10 258 o (10,02 Kio) | 2 937 o (2,87 Kio) | [edition-inspector.js](../../app/static/edition-inspector.js) |
| Inspecteur CSS (existant) | Fiche avec éditions physiques | 6 197 o (6,05 Kio) | 1 735 o (1,69 Kio) | [edition-inspector.css](../../app/static/edition-inspector.css) |

Empreinte SHA-256 du bundle vendor non modifié :
`3d1bea374ab1b703cc5c4105358eec63c4465efdc573931dc116e34a0a190c1b`.

## Licence et provenance

- **Bibliothèque** : GSAP `3.15.1` (cœur uniquement, aucun plugin, aucun installateur).
- **Provenance prépositionnée** : [EDITION_GSAP_UPSTREAM.json](EDITION_GSAP_UPSTREAM.json) et [edition-gsap-3.15.1.min.js](../../app/static/vendor/edition-gsap-3.15.1.min.js).
- **Licence déclarée** : GSAP Standard « no charge » License (`https://gsap.com/standard-license`), Copyright 2026 GreenSock, auteur Jack Doyle. L’en-tête de licence dans le fichier vendor est conservé intégralement et sans modification.
- **Validation juridique avant publication** : la compatibilité de redistribution de la **GSAP Standard License** avec le périmètre de publication de CineVault reste **à confirmer par Codex avant toute publication**.

## Vérifications exécutées et commandes à rejouer

### Exécutées dans cet environnement (sandbox hors réseau)

1. Syntaxe JavaScript (`node --check`) sur `app/static/edition-inspector.js` et `app/static/edition-motion.js` : **OK**.
2. Banc Node.js avec le bundle réel `app/static/vendor/edition-gsap-3.15.1.min.js` + `app/static/edition-motion.js` (jeu volume/à plat, opacité lisible dès `t=0`, non-aplatissement 3D, nettoyage complet à la fin, changements rapides successifs et annulation en cours de geste sans mutation résiduelle, `.vault-object` intact) : **OK**.
3. Compilation syntaxique Python (`python -m py_compile`) sur [test_edition_motion.py](../../tests/test_edition_motion.py) et [verify.py](../../lab/antigravity/vault-gsap-edition-cue/verify.py) ainsi que `--help` : **OK**.
4. Validation des liens documentaires hors ligne (`python scripts/check_docs.py`) : **OK**.

### À exécuter dans l’environnement Flask + Playwright (non installés dans le sandbox)

Tests contrats Flask/Jinja :

```bash
python -m pytest -q tests/test_edition_motion.py tests/test_enterprise_catalogue.py tests/test_delivery_security_contracts.py
```

Banc Playwright contre une fiche multi-éditions en cours d’exécution (URL directe ou fixture) :

```bash
python lab/antigravity/vault-gsap-edition-cue/verify.py \
  --url http://127.0.0.1:5000/films/<film-id> \
  --output ./artifacts/vault-gsap-edition-cue \
  --browser chromium
```

Ou en mode autonome (lance l’application Flask/Jinja locale avec une fiche multi-éditions Blu-ray/DVD/VHS) :

```bash
python lab/antigravity/vault-gsap-edition-cue/verify.py \
  --output ./artifacts/vault-gsap-edition-cue \
  --browser chromium
```

Le banc vérifie explicitement : absence de chargement GSAP avant ouverture, chargement à la demande après ouverture, temps au nouvel état (`timeToNewStateMs`), lisibilité immédiate (`opacity >= 0.72`), isolation `.vault-object` + drag pointeur, changements successifs et annulation (face / zoom / `pointerdown`), fermeture immédiate et navigation « Voir les exemplaires », nouvelle ouverture sans re-téléchargement, démarrage lent (premier changement sans animation ni rejeu tardif), erreur de chargement et reprise, mouvement réduit initial et basculé en plein geste, usage sans JavaScript, et zéro violation CSP ni erreur console.

## Qualification et limites

La paire Web `921db8d603484133d625017d6a9f0fd3963b1bcf` / API `95b49ded7e815fbb093fded0e5c4b8b47b9069a5` a été testée sur le véritable corpus local et trois éditions de démonstration déclarées. Les neuf scénarios fonctionnels réussissent séparément dans Chromium et Firefox, y compris le changement rapide, la rotation à la souris, les interruptions par face/zoom, la fermeture, le repli sans JS et après un échec de chargement, et les préférences de mouvement. Le banc fonctionnel contrôlait précisément les événements, pas l’accessibilité clavier de bout en bout ; un autre banc mesure la navigation réelle par Tab et flèches.

Le module et le vendor sont maintenant inclus dans la liste explicite des ressources statiques négociant gzip. Les réponses HTML, les sessions et API ne sont pas concernées. Le fichier vendor inchangé correspond à l’archive npm et à son empreinte SHA-256. [Notice](../../app/static/vendor/GSAP-NOTICE.txt). Le [contrat GSAP (Webflow § 9)](https://webflow.com/legal/product-terms#9-gsap-software-license-agreement) distingue l’usage dans une application web et les outils concurrents de création d’animations ; CineVault est une application de vidéothèque. L’artefact GSAP garde sa licence, n’est pas transféré sous MIT et aucune publication n’est effectuée par cette qualification.

### Comparaison au clavier sur deux moteurs

Le [banc de mesure](../../lab/antigravity/vault-cue-motion-measurement/measure.py) ouvre un nouveau contexte par essai et atteint le sélecteur par huit pressions de Tab. Les flèches changent réellement l'édition. Conditions communes au témoin `8ce1daf` et au candidat `921db8d` sur l'API `95b49de`. Corpus local, mêmes trois éditions synthétiques, fenêtres de mesure de 500 ms, 390 et 1440 px, mouvement normal et réduit. Les 160 essais et 12 variantes d'interruption ont réussi. Les images horodatées montrent l'entrée du boîtier et la lisibilité du titre après le geste.

| Moteur / largeur | p95 DOM témoin → GSAP | p95 des frames témoin → GSAP | Calage GSAP p95 |
| --- | ---: | ---: | ---: |
| Chromium / 390 | 1,33 → 7,79 ms | 17,80 → 17,91 ms | 297,68 ms |
| Chromium / 1440 | 0,40 → 7,05 ms | 17,90 → 18,11 ms | 296,81 ms |
| Firefox / 390 | 1,00 → 7,55 ms | 9,00 → 9,00 ms | 291,55 ms |
| Firefox / 1440 | 1,00 → 6,55 ms | 9,00 → 10,00 ms | 289,00 ms |

Le mouvement réduit n’a déclenché aucune animation ni demande de bibliothèque. Chromium n’a enregistré aucune longue tâche dans le comparatif initial. Firefox ne fournit pas cette mesure dans ce banc. Les 5 à 8 ms supplémentaires côté DOM en mouvement normal restent dans la première frame locale dans la plupart des essais. Le titre reste lisible et le sélecteur conserve le focus.

Le Web `eff8ed1` et l’API `95b49de` ont servi au rejeu de 41 cycles de clavier par moteur dans Chromium avec CPU ×4 et WebKit 26.6. Aucun tween ciblé ne reste après les cycles de changement, fermeture, zoom et réduction du mouvement. WebKit a aussi exécuté 40 gestes isolés à 390 et 1440 px, avec les deux préférences. Son p95 d’intervalle entre frames atteint 39 ms. La série Chromium ×4, instrumentée sous charge concurrente, relève un p95 de 122,5 ms et une hausse de mémoire JavaScript après GC, de 2,50 à 2,92 Mo. Le dossier local `plan/vault-motion-workflows.md` porte la méthode, les reçus et la qualification encore nécessaire.

Le registre de modules du navigateur peut mémoriser l’échec d’un import ESM pendant toute la durée d’un document. L’inspecteur natif reste fonctionnel et un rechargement permet une nouvelle tentative. La stabilité sous charge, la mesure sur appareil physique et la revue artistique humaine restent à qualifier.

### Finition des métadonnées

Le changement d’édition anime les métadonnées en un seul bloc. Le mouvement du boîtier et celui du titre gardent leur placement dans la séquence de 285 ms. Une annulation restaure les styles du bloc et du titre, y compris au clavier avec la fermeture ou pendant un passage au mouvement réduit.

Le banc Chromium a alterné quatre séries de 20 changements, à 390 px avec CPU ×4. Le p95 de la version ligne par ligne varie de 33,4 à 50 ms et celui de la version groupée de 16,8 à 33,3 ms. Les séries groupées comptent 12 et 13 longues tâches, contre 19 et 23 pour la référence. Les captures aux mêmes instants dans Chromium et Firefox documentent le mouvement. Les charges système diffèrent entre séries et les mesures sur appareils physiques restent ouvertes.

Références : [Mouvement · CineVault Magnum Opus](../design/MOTION_SYSTEM.md) · [Contrôles de sécurité](DELIVERY_SECURITY_CHECKS.md).
