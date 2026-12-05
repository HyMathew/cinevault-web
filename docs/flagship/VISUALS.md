# Identité graphique et sources

Les visuels de la vitrine suivent la direction Auteur : encre nocturne (`#100d18`), lavande (`#cab7ff`) et ivoire (`#f6f1ff`), serif en grands titres et composition de projection. La bannière place les écrans authentiques côte à côte, avec leur cadrage complet, pour distinguer les usages sur ordinateur et mobile.

- Bannière et aperçu social prévu : `banner.png`, 1280 × 640, fichier PNG sous 1 Mo.
- Source reproductible : `build-banner.py`, Pillow 13.0.0, polices locales Georgia, Georgia italique, Arial et Consolas. Les polices ne sont pas redistribuées.
- Les JPEG proviennent des captures de l'instance locale Auteur ; [empreintes](capture-provenance.json), [reçu expurgé](browser-review.json) et [crédits des ressources](CREDITS.md).

Pour régénérer la bannière, exécuter depuis ce dossier, dans un environnement Python où Pillow 13.0.0 est installé :

```sh
python build-banner.py --fonts /chemin/vers/polices
```

Le répertoire doit contenir les fichiers `georgia.ttf`, `georgiai.ttf`, `arial.ttf`, `arialbd.ttf` et `consola.ttf` sous leur nom exact. Le fichier `banner.png` est le résultat final, consultable indépendamment des outils de génération.
