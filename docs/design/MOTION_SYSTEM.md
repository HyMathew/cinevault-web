# Mouvement · CineVault Director’s Cut

Le mouvement sert la continuité entre un choix, son résultat et le retour. Le site conserve les URLs et historiques de navigation de Flask. Les interactions métier gardent leur validation côté serveur.

| Niveau | Interaction | Mouvement | Repli |
| --- | --- | --- | --- |
| Fonctionnel | Survol des boîtiers et ouverture de la recherche | 150 à 190 ms. Déplacement de 3 px pour les boîtiers, légère translation et opacité pour le dialogue. | Styles natifs, focus et contrôles inchangés. Le survol est limité aux pointeurs qui le prennent en charge. |
| Cinématique | Changement de film au Spotlight | 260 ms, montée de 5 px et fondu du cartouche et du cadre. Courbe `cubic-bezier(.22,.70,.32,1)`. | Les liens GET sélectionnent le même film. En mouvement réduit, le changement est immédiat après décodage de l’image. |
| Signature | Catalogue vers fiche et retour | 360 ms, position et dimensions de la même affiche entre deux documents. Courbe `cubic-bezier(.21,.72,.27,1)`. | Navigation HTML normale sur moteurs incompatibles, image non prête, mouvement réduit ou destinations hors du couple catalogue et fiche. |

## Interruption

Le Spotlight répond au choix explicite. Une nouvelle sélection invalide tout décodage plus ancien et annule l’animation précédente. Les titres, crédits et actions sont remplacés ensemble. La position de focus reste sur le choix lorsque la navigation s’y fait, et un message de statut annonce le titre. Les URLs restent partageables.

La transition affiche nomme une seule image, après validation du couple de routes et de l’origine. Le nom temporaire est retiré à la fin de la transition pour permettre une nouvelle navigation et un retour par historique. L’image n’est jamais attendue pour envoyer la requête de navigation.

Le navigateur reçoit la règle d’activation dans le document initial du catalogue et de la fiche. L’en-tête CSP autorise le hachage de cette seule règle sur ces routes. Les styles qui pilotent le mouvement restent dans la feuille dédiée.

## Arbitrage

Le prototype a isolé une transition de navigateur interdocuments et un repli natif. GSAP Flip mesure le déplacement d’éléments déjà présents dans un document. Dans ce produit multipage, l’intégration de Flip aurait exigé de reproduire une partie de la navigation native. Le Spotlight utilise une seule animation WAAPI. Les rails utilisent le défilement natif. Aucune boucle, précharge globale d’affiches ni surcouche au défilement.

Les durées concernent des effets d’interface, indépendants du temps réseau et du serveur. Les mesures et démonstrations de navigateur sont conservées avec la livraison.
