# Inventaire de provenance des médias de démonstration

Contrôle hors ligne de provenance et d’intégrité des médias de démonstration CineVault, aligné sur [app/demo_media.py](../../app/demo_media.py) sans modifier le runtime ni les contenus gérés. Il complète [ASSET_PROVENANCE.md](../design/ASSET_PROVENANCE.md).

## Périmètre et limites

- **Champs lus** : `version`, `asset_root`, `films`, types `poster`/`backdrop`, `attribution` (`sourceUrl`, `license`, `licenseUrl`) et `variants` (`path`, `sha256` optionnel). La validation complète de la structure applicative reste assurée par `app/demo_media.py`.
- **Reçu JSON** : un résultat par type de média (`poster`, `backdrop`) contenant la source HTTPS sans requête ni fragment, la licence déclarée, chaque fichier relatif `.webp` et son empreinte SHA-256 réelle, sans chemin absolu ni accès réseau.
- **Limite juridique** : aucune liste exhaustive de licences ni déduction de droits ; le reçu vérifie uniquement l’intégrité des fichiers et la présence des mentions déclarées.

## Statuts et codes de sortie

| Code | Statut | Condition |
| --- | --- | --- |
| `0` | `ok` | Fichiers rattachés à la racine, empreintes conformes (si déclarées) et mentions de provenance renseignées. |
| `2` | `review` | Entrée de provenance absente ou ambiguë (`missing_source`, `invalid_source`, `missing_license`, `ambiguous_license`, `missing_license_url`, `invalid_license_url`). |
| `1` | `refused` | Fichier hors racine ou lien symbolique (`file_outside_root`), fichier absent (`file_missing`), empreinte manifeste discordante (`digest_mismatch`) ou manifeste invalide. Aucun fichier `--output` n’est écrit. |

## Exécution et tests hors ligne

```bash
python scripts/check_demo_media_provenance.py --manifest /chemin/local/manifest.json --output receipt.json
python -m pytest -q tests/test_demo_media_provenance.py
python -m unittest -v tests/test_demo_media_provenance.py
```

Le contrôle repose uniquement sur la bibliothèque standard Python ([scripts/check_demo_media_provenance.py](../../scripts/check_demo_media_provenance.py)) et les cas synthétiques de [tests/test_demo_media_provenance.py](../../tests/test_demo_media_provenance.py).
