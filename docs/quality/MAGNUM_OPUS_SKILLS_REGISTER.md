# Registre des compétences Magnum Opus

Ce registre s’appuie sur les reçus de Magnum Opus et précise les preuves historiques encore utiles. L’installation d’un runtime, la consultation de son skill et son utilisation sur le produit sont des observations distinctes. Les liens relatifs aux reçus figurent dans le dossier de livraison local Magnum Opus.

## Compétences activées

| Compétence et origine | Version, licence et installation | Exécution et résultat | Preuve et décision |
| --- | --- | --- | --- |
| 21st.dev, CLI et registre | CLI 1.18.1. OAuth connecté à la date du reçu. Composant récupéré avec licence MIT vérifiée pour cet élément. | Recherche et récupération d’une galerie. Revue locale de l’usage Chroma avec sorties de CLI. | `receipts/21st-authenticated-catalogue.json`, `receipts/21st-ui-review-chroma.json`. Le composant est archivé comme référence. La génération hébergée était désactivée et les crédits à zéro dans `receipts/21st-account.json`. Le MCP, la génération et l’intégration d’un composant restent ouverts. |
| Impeccable CineVault | Adaptation locale Apache-2.0, dérivée du commit `035c8f319edd019936525a062fe99e83ca8d12c6`. Disponible dans le dépôt. | Lecture, audit et polish appliqués au travail d’inventaire et à la galerie. Le contraste du libellé d’affiche en Studio a été mesuré, corrigé et rejoué. Le contrôle distingue l’état matériel et la circulation et vérifie le vrai Tab. | [Adaptation et provenance](../../.agents/skills/impeccable-cinevault/ATTRIBUTION.md). `receipts/studio-inventory-product.json`, `receipts/component-gallery.json`. Application locale intégrée. Les modes amont ont un périmètre distinct. |
| Superpowers | Version de workflow 7.0.1 fournie par Codex. Sources et licence du paquet à inventorier pour la remise. | Isolation par worktree, test rouge avant correction du statut dynamique et du contraste, puis preuves sur le commit exact. | `plan/verify-component-gallery.py`, `receipts/component-gallery-exact-03/receipt.json`. Workflow appliqué, aucune dépendance de production. |

## Familles prioritaires à qualifier

| Famille | Travail établi | Qualification restante |
| --- | --- | --- |
| Impeccable amont | Source et révision établies dans le document d’attribution local. L’adaptation couvre audit et polish pour CineVault. | Vérifier les modes disponibles et exécuter les modes pertinents sur une cible avec preuve attribuable. |
| Taste Skill et Anthropic Frontend Design | Sources identifiées dans le master. | Conserver révisions, licences, scripts inspectés et deux compositions comparables construites avec les méthodes effectivement chargées. |
| UI/UX Pro Max | Source identifiée dans le master. | Attribuer une application de densité ou hiérarchie à la compétence réellement chargée. |
| Emil Kowalski Design Engineering | Les workflows `animate` et `animation-performance` de la référence MIT `64eb3deb9a5fbfa041faf783e0bc3fd635872e9c` ont guidé le Spotlight. | Indication d’état, pistes opacity et transform, interruption et repli clavier appliqués au Web `becba1c`. Le banc compare 80 gestes. Reçu `receipts/spotlight-motion-product.json`. Qualifier l’application aux autres interactions signatures. |
| GSAP Official Skills | Ressource identifiée. Timeline GSAP réellement exécutée dans LAB-01. | Vérifier révision et licence des skills, identifier le workflow effectivement appliqué et son résultat. |
| MengTo Skills | Source identifiée dans le master. | Vérifier révision, licence et compatibilité, puis relever un résultat de développement créatif attribuable. |
| Anti-Slop | Source identifiée dans le master. | Exécuter une critique avant et après sur des états réels, avec corrections vérifiables et contrôle visuel. |
| Modern Web Guidance | Source identifiée. | Rattacher une décision ou un contrôle dédié à un workflow effectivement chargé. |
| Web Quality Skills | Workflow Performance chargé à `afa8da942115f2961fdbfa80807ea0b232ff6c00` (MIT), incluant la méthode de mesure. | Un budget par type de ressource et 30 visites de cinq routes sur le Web `9111a69`, avec données terrain déclarées indisponibles. Rapport local `plan/public-resource-budget.md`. [Source Performance](https://github.com/addyosmani/web-quality-skills/blob/afa8da942115f2961fdbfa80807ea0b232ff6c00/skills/performance/SKILL.md) |

## Bibliothèques essayées

| Bibliothèque | Essai | Décision actuelle |
| --- | --- | --- |
| WAAPI, GSAP 3.15.1 et Motion 14.14.0 | Triplet exécutable en LAB-01 sur les mêmes données, avec interruption et enregistrements. Licences et archives dans `lab/lab-01/vendor/manifest.json`. | Comparaison qualifiée en laboratoire. Les moteurs GSAP et Motion restent hors du produit. |
| CSS 3D et Three.js | Comparaison en LAB-02 sur plusieurs éditions. | Le boîtier produit expose une alternative à plat et ses commandes sont vérifiées dans le banc Vault. |
| Scroll Snap et Embla 8.6.0 MIT | LAB-03 sous Chrome et Firefox, même rail, clavier et toucher émulé. | Scroll Snap retenu pour la tâche testée. |
| SVG avec WAAPI, Lottie Web Light et Rive | LAB-04, geste identique sur la variante SVG et Lottie. Rive compile et rend quatre images. | L’export Rive Web signé reste soumis à la condition documentée. |
| HTML/SVG et D3 | LAB-05, voisinage et liste à partir du même fonds. | Le produit expose le voisinage en HTML et une liste des résultats. |
| Pillow et extraction alternative | LAB-06 sur les affiches et photogrammes autorisés. | Palettes pré-calculées, contrôles de contraste et couverture documentés. |

Les familles complémentaires et la recherche de nouvelles compétences restent ouvertes dans le registre principal des exigences. Les bancs attestent les scénarios nommés avec leurs versions propres.
