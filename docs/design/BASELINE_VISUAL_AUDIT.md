# Référence visuelle Signature

Les captures du 28 novembre 2026 sont issues du commit Web `b2dfac18d01580dee018125fdb7de0f9dd5cc9f8` et de l’API `48a8aa1e9626c38f37b0c7c7ae2a0bc26cd249e4`. Chrome 158 a visité 24 écrans ou états en 1440 × 960 et 390 × 844. Les huit films fictifs ont été enregistrés dans un stockage JSON jetable via les formulaires réels. Les captures et le reçu se trouvent dans le dossier de preuve de la mission, sous `baseline-reference-screens/` et `baseline-reference.json`.

| Écran et preuve | Observation | Priorité |
| --- | --- | --- |
| Accueil · `accueil-1440.png` | Le texte et les actions occupent la gauche. La zone droite reste vide et le premier indice visuel du catalogue apparaît sous une grande séparation. | Rendre l’entrée cinématographique et montrer un extrait du fonds dès l’accueil. |
| Catalogue · `catalogue-390.png` | Trois boutons valideurs captent l’attention avant les films. Un bouton ambre se répète ensuite à chaque résultat. Les cadres sans affiche ont une emprise de 96 × 144 px. | Installer un rythme compact. Réserver l’accent à la recherche. |
| Fiche · `fiche-1440.png` et `actual-film-desktop.png` | La disponibilité, le synopsis et l’image sont très éloignés. Le titre apparaît à nouveau dans l’affiche de remplacement. | Rassembler les informations de décision et utiliser un état d’image indisponible concis. |
| Collection · `collection-390.png` et `actual-collection-mobile.png` | L’introduction, les liens d’activité, les filtres et la réinitialisation précèdent les résultats. La liste commence au voisinage du pli. | Rendre visibles les catégories utiles et réduire l’entête. |
| Annuaire · `annuaire-1440.png` | Le compte et ses contrôles sont lisibles, mais le titre ne situe pas l’écran par rapport aux autres outils de gestion. Les boutons d’enregistrement changent de largeur selon l’identifiant. | Afficher l’emplacement dans la navigation et stabiliser la grille. |

Deux revues indépendantes sur les sources du même commit ont confirmé les priorités de navigation, de hiérarchie du catalogue et de densité de la collection. Leurs rapports sont conservés dans le dossier de preuve, sous `review-patterns/` et `review-operations/`. La campagne de référence comprend aussi 541 tests Web et 50 contrôles du parcours Chrome existant. L’audit visuel ne mesure pas encore les contrastes ni les performances comparées.
