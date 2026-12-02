# Registre des compétences Magnum Opus

Ce registre s’appuie sur les reçus de Magnum Opus et précise les preuves historiques encore utiles. L’installation d’un runtime, la consultation de son skill et son utilisation sur le produit sont des observations distinctes. Les liens relatifs aux reçus figurent dans le dossier de livraison local Magnum Opus.

## Compétences activées

| Compétence et origine | Version, licence et installation | Exécution et résultat | Preuve et décision |
| --- | --- | --- | --- |
| 21st.dev, CLI et registre | CLI 1.18.1. OAuth connecté à la date du reçu. Picture Rail Image Gallery, créé par @dhxwhy sous MIT. | Recherche et récupération via le CLI, contrôle de Chroma et montage réel du composant dans un laboratoire isolé. Antigravity et Codex ont comparé le composant et un rail natif sur six affiches, dans Chromium et Firefox. | [Source et licence](https://preview.21st.dev/%40dhxwhy/components/picture-rail-gallery). Banc au SHA `73ec63e`, reçu `receipts/21st-rail-73ec63e-01/qualification.json`. Le comparatif écarte l’intégration pour ce parcours. La génération hébergée et une session MCP demeurent ouvertes. |
| React Best Practices | Guide local Vercel 1.0.0, appliqué au laboratoire React 19.3.1 avec Vite 8.3.8. | Imports directs, données locales sans cascade et JavaScript React absent du témoin natif. | Le banc mesure 264 041 octets JavaScript sur la variante 21st.dev et 7 641 octets sur le témoin natif. L’application continue sur Flask et Jinja. |
| Impeccable CineVault | Adaptation locale Apache-2.0, dérivée du commit `035c8f319edd019936525a062fe99e83ca8d12c6`. Disponible dans le dépôt. | Lecture, audit et polish appliqués au travail d’inventaire et à la galerie. Le contraste du libellé d’affiche en Studio a été mesuré, corrigé et rejoué. Le contrôle distingue l’état matériel et la circulation et vérifie le vrai Tab. | [Adaptation et provenance](../../.agents/skills/impeccable-cinevault/ATTRIBUTION.md). `receipts/studio-inventory-product.json`, `receipts/component-gallery.json`. Application locale intégrée. Les modes amont ont un périmètre distinct. |
| GSAP Official Skills | Source MIT `aed9cfd3277740755f6bfc1155c7aa645403b760`. Les guides `gsap-timeline` et `gsap-performance` ont été chargés depuis une référence localement épinglée. | Décompte des tweens et vérification de leur disparition après 41 cycles sur chacun des deux moteurs. Rejeu du zoom, de la préférence de mouvement, du choix et du retour du focus. | `plan/vault-motion-workflows.md` et reçus `vault-lifecycle-eff8ed1-*-05`. [Rôle dans le Vault](VAULT_EDITION_MOTION.md). La licence des guides est indépendante de celle du moteur GSAP. |
| Modern Web Guidance | Source Apache-2.0 `9eb7c2884b645e85d6da1731fcaa96f5146f01a6`. CLI `1.0.3` vérifié, isolé et sans télémétrie. | Recherche et récupération du guide `motion`. Contrôle de l’état final et du focus à la bascule de préférence avec le sélecteur natif. | `plan/vault-motion-workflows.md`. [Guide amont](https://github.com/GoogleChrome/modern-web-guidance/blob/9eb7c2884b645e85d6da1731fcaa96f5146f01a6/guides/ui-behaviors/motion.md). Indépendant du runtime de l’application. |
| Superpowers | Version de workflow 7.0.1 fournie par Codex. Sources et licence du paquet à inventorier pour la remise. | Isolation par worktree, test rouge avant correction du statut dynamique et du contraste, puis preuves sur le commit exact. | `plan/verify-component-gallery.py`, `receipts/component-gallery-exact-03/receipt.json`. Workflow appliqué, aucune dépendance de production. |

## Familles prioritaires à qualifier

| Famille | Travail établi | Qualification restante |
| --- | --- | --- |
| Impeccable amont | Source et révision établies dans le document d’attribution local. L’adaptation couvre audit et polish pour CineVault. | Vérifier les modes disponibles et exécuter les modes pertinents sur une cible avec preuve attribuable. |
| Taste Skill et Anthropic Frontend Design | Sources identifiées dans le master. | Conserver révisions, licences, scripts inspectés et deux compositions comparables construites avec les méthodes effectivement chargées. |
| UI/UX Pro Max | Source identifiée dans le master. | Attribuer une application de densité ou hiérarchie à la compétence réellement chargée. |
| Emil Kowalski Design Engineering | Les workflows `animate` et `animation-performance` de la référence MIT `64eb3deb9a5fbfa041faf783e0bc3fd635872e9c` ont guidé le Spotlight. | Indication d’état, pistes opacity et transform, interruption et repli clavier appliqués au Web `becba1c`. Le banc compare 80 gestes. Reçu `receipts/spotlight-motion-product.json`. Qualifier l’application aux autres interactions signatures. |
| MengTo Skills | Source identifiée dans le master. | Vérifier révision, licence et compatibilité, puis relever un résultat de développement créatif attribuable. |
| Anti-Slop | Source identifiée dans le master. | Exécuter une critique avant et après sur des états réels, avec corrections vérifiables et contrôle visuel. |
| Web Quality Skills | Workflow Performance chargé à `afa8da942115f2961fdbfa80807ea0b232ff6c00` (MIT), incluant la méthode de mesure. | Un budget par type de ressource et 30 visites de cinq routes sur le Web `9111a69`, avec données terrain déclarées indisponibles. Rapport local `plan/public-resource-budget.md`. [Source Performance](https://github.com/addyosmani/web-quality-skills/blob/afa8da942115f2961fdbfa80807ea0b232ff6c00/skills/performance/SKILL.md) |

## Bibliothèques essayées

| Bibliothèque | Essai | Décision actuelle |
| --- | --- | --- |
| WAAPI, GSAP 3.15.1 et Motion 14.14.0 | Triplet exécutable en LAB-01 sur les mêmes données, avec interruption et enregistrements. Licences et archives dans `lab/lab-01/vendor/manifest.json`. | WAAPI au Spotlight. GSAP cœur intégré au calage multi-éditions, à la demande. Motion conserve le comparatif de laboratoire. [Vault](VAULT_EDITION_MOTION.md) |
| CSS 3D et Three.js | Comparaison en LAB-02 sur plusieurs éditions. | Le boîtier produit expose une alternative à plat et ses commandes sont vérifiées dans le banc Vault. |
| Scroll Snap et Embla 8.6.0 MIT | LAB-03 sous Chrome et Firefox, même rail, clavier et toucher émulé. | Scroll Snap retenu pour la tâche testée. |
| SVG avec WAAPI, Lottie Web Light et Rive | LAB-04, geste identique sur la variante SVG et Lottie. Rive compile et rend quatre images. | L’export Rive Web signé reste soumis à la condition documentée. |
| HTML/SVG et D3 7.9.2 | LAB-05, voisinage et liste à partir du même fonds. | D3 intégré pour la chronologie optionnelle. La liste HTML reste utilisable au clavier et sans module. [Atlas](ATLAS_CHRONOLOGY.md) |
| Pillow et extraction alternative | LAB-06 sur les affiches et photogrammes autorisés. | Palettes pré-calculées, contrôles de contraste et couverture documentés. |

Les familles complémentaires et la recherche de nouvelles compétences restent ouvertes dans le registre principal des exigences. Les bancs attestent les scénarios nommés avec leurs versions propres.
