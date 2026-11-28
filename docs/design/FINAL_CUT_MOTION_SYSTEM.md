# Mouvement · The Final Cut

## Projection

Le diptyque associe une image de séance à une colonne stable contenant le titre et la circulation. À chaque sélection tactile ou à la souris, l’ancienne image reste brièvement comme calque sortant. La nouvelle s’installe sur le même écran sur 350 ms, en passant de l’échelle 1,045 à 1, avec montée d’opacité. Le calque sortant évolue de l’échelle 1 à 1,018. La courbe est `cubic-bezier(.21,.72,.27,1)`. Les informations et les liens correspondent immédiatement à l’image choisie dès son décodage.

Un identifiant de sélection écarte les décodages obsolètes. Les animations actives sont annulées avant un nouveau rendu. Le calque temporaire disparaît à la fin, à l’interruption et au départ de la page. Au clavier et avec mouvement réduit, la sélection change directement après décodage. Le lien GET reste disponible et constitue le repli quand le chargement ou le décodage échoue.

Le navigateur importe les éléments issus du gabarit dans le document courant avant de demander le décodage. Les URL, l’état courant, le statut annoncé et le retour dans l’historique sont contrôlés ensemble.

## Continuité d’affiche

L’API de transition interdocuments conserve le parcours catalogue, fiche et retour de Director’s Cut. Le passage reste lié à une affiche identifiable et déjà disponible. La préférence utilisateur, l’origine et la route sont vérifiées. Les autres parcours utilisent leur navigation native. La règle d’activation conserve son autorisation CSP par hachage exact.

## Boîtier

Une action explicite ouvre un dialogue natif. Le mouvement CSS de 380 ms montre l’orientation du recto, de la tranche et du dos éditorial. Les descriptions textuelles affichent la même information. La sélection annonce la face. Le focus revient au bouton d’origine après fermeture. Avec mouvement réduit, l’orientation change directement. La fiche et les éditions restent accessibles depuis la carte, y compris sans JavaScript.

## Mesure et choix technique

Le laboratoire compare Web Animations et GSAP sur le même contenu. Les transitions utilisent deux images et les mêmes transformations. Sur un essai Chrome 158 à CPU ×4, les p95 observés sont proches à 390 et 1 440 px. Le pire intervalle observé est d’environ 33 ms sur la variante native, 42 ms sur la variante GSAP. Ces résultats décrivent des intervalles `requestAnimationFrame` dans un banc émulé. Ils ne mesurent ni les saccades terrain, ni le GPU d’un téléphone.

GSAP apporte une vraie ligne de temps et convient à des séquences plus élaborées. Le diptyque utilise deux effets simultanés et une annulation unique. La mise en production du candidat retient Web Animations pour garder ce geste indépendant d’un runtime tiers. Le prototype externe supplémentaire avec volet par masque reste dans le laboratoire pour comparaison.

[Système visuel](DESIGN_SYSTEM.md) · [Référence Director’s Cut](FINAL_CUT_BASELINE.md)
