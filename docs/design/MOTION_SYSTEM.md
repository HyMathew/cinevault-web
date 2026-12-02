# Mouvement · CineVault Magnum Opus

Le mouvement sert la continuité entre un choix, son résultat et le retour. Le site conserve les URLs et historiques de navigation de Flask. Les interactions métier gardent leur validation côté serveur.

| Niveau | Interaction | Mouvement | Repli |
| --- | --- | --- | --- |
| Fonctionnel | Survol des boîtiers et ouverture de la recherche | 150 à 190 ms. Déplacement de 3 px pour les boîtiers, translation de 9 px pour le dialogue, dont le champ reste visible dès la première image. | Styles natifs, focus et contrôles inchangés. Le survol est limité aux pointeurs qui le prennent en charge. |
| Cinématique | Changement de film au Spotlight | Le titre répond au geste. Les métadonnées suivent à 38 ms et les actions à 67 ms. Le photogramme apparaît à son décodage par un effet de 265 ms. Chaque piste utilise la même courbe `cubic-bezier(.21,.72,.27,1)`. | Clavier et mouvement réduit affichent la sélection sans animation. Les liens GET produisent le même résultat et gardent l’historique natif. |
| Signature | Catalogue vers fiche et retour | 360 ms, position et dimensions de la même affiche entre deux documents. Courbe `cubic-bezier(.21,.72,.27,1)`. | Navigation HTML normale sur moteurs incompatibles, image non prête, mouvement réduit ou destinations hors du couple catalogue et fiche. |

## Interruption

Le Spotlight répond au choix explicite. Une nouvelle sélection annule les pistes précédentes. Un photogramme décodé en arrière-plan ne peut modifier que son propre panneau encore actif. Un échec média affiche « Photogramme indisponible » sans retirer la notice. Les titres, crédits et actions sont remplacés ensemble. La position de focus reste sur le choix lorsque la navigation s’y fait, et un message de statut annonce le titre. Les URLs restent partageables.

Quand le navigateur retrouve la connexion, la sélection courante peut reprendre un photogramme en échec. La reprise conserve l’URL, la notice, le focus et les actions. Une réponse arrivée après un autre choix est ignorée. L’image revient sans animation si le mouvement est réduit.

La transition affiche nomme une seule image, après validation du couple de routes et de l’origine. Le nom temporaire est retiré à la fin de la transition pour permettre une nouvelle navigation et un retour par historique. L’image n’est jamais attendue pour envoyer la requête de navigation.

Le navigateur reçoit la règle d’activation dans le document initial du catalogue et de la fiche. L’en-tête CSP autorise le hachage de cette seule règle sur ces routes. Les styles qui pilotent le mouvement restent dans la feuille dédiée.

La recherche rapide rend le dialogue opaque dès son ouverture et déplace seulement sa surface. Au clavier, le champ reçoit immédiatement le focus et Échap le rend au déclencheur. La fermeture et la saisie suivante invalident les réponses en cours. Le mode de mouvement réduit ouvre le dialogue sans translation.

## Arbitrage

Le prototype a isolé une transition de navigateur interdocuments et un repli natif. GSAP Flip mesure le déplacement d’éléments déjà présents dans un document. Dans ce produit multipage, l’intégration de Flip aurait exigé de reproduire une partie de la navigation native. Le Spotlight reprend les pistes distinctes du LAB-01 avec WAAPI et conserve le rythme court du geste de sélection. Le CLS, les temps locaux et les limites de l’adaptation sont suivis dans le banc Magnum Opus. Les rails utilisent le défilement natif. Aucune boucle, précharge globale d’affiches ni surcouche au défilement.

Les durées concernent des effets d’interface, indépendants du temps réseau et du serveur. Les mesures et démonstrations de navigateur sont conservées avec la livraison.

## Calage physique d’édition et repères temporels

Le boîtier conserve la rotation native, le zoom et la vue à plat. Le changement d’édition synchronise immédiatement les données, puis une timeline GSAP cœur de 285 ms au maximum coordonne le calage de l’objet, le titre et les propriétés d’édition. Le sélecteur focalisé reste immobile. Chaque nouveau geste annule le calage en cours et restaure les styles précédents. La préférence mouvement réduit supprime la timeline. La bibliothèque est demandée à l’ouverture d’un inspecteur multi-éditions lorsque le mouvement est autorisé. [Contrat et repli](../quality/VAULT_EDITION_MOTION.md)

L’Atlas emploie D3 pour l’échelle linéaire, les jointures et la géométrie, sans boucle d’animation. Les repères sont accessibles par clavier et forme, avec une liste native persistante. [Chronologie](../quality/ATLAS_CHRONOLOGY.md).
