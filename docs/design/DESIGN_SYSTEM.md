# Système visuel Signature

La direction et les arbitrages figurent dans [DESIGN.md](../../DESIGN.md). La [galerie locale](components.html) charge les deux feuilles CSS de l’application. Les exemples montrent les composants sans envoyer de formulaire.

| Rôle | Variable | Valeur |
| --- | --- | --- |
| Fond | `--bg` | `#1b1718` |
| Surface de contrôle | `--surface` | `#272022` |
| Texte | `--text` | `#f8f0e8` |
| Texte secondaire | `--muted` | `#d5c4bd` |
| Action et focus | `--accent` | `#efb39e` |
| Bordure de contrôle | `--control-border` | `#9c8179` |
| Disponibilité positive | `--success` | `#b9d6b7` |
| Action destructive secondaire | `--danger` | `#ffd1c8` |

Les titres de page sont en Georgia. Les boutons et champs utilisent Arial, Helvetica ou la sans-serif système. Les informations chiffrées de gestion utilisent des chiffres tabulaires. La grille partage les mêmes marges horizontales que le pied de page.

Les contrôles courants ont une hauteur minimale de 44 px. Les liens de résultat englobent leur libellé sur au moins 32 px de haut. Le focus conserve un contour contrasté. Les opacités seules n’indiquent aucune disponibilité. Les transitions de couleur suivent la préférence de mouvement.

Le texte du film et de sa disponibilité est fourni par l’API. Une image manquante reçoit le cadre de marque et un libellé court. Les photos de films et leurs crédits gardent la figure et le lien existants. L’affiche de référence occupe un ratio 2:3. L’accueil sélectionne une image éditoriale locale de 540 ou 900 px, avec dimensions réservées et priorité de chargement haute. Elle présente l’ambiance de la vidéothèque indépendamment des titres réels.

Le symbole représente deux cadres inclinés, tracés en monochrome dans le navigateur. La version 64 × 64 utilisée comme favicon est un rendu PNG du même symbole, sur la couleur de fond Signature.

La galerie présente les actions, les champs de recherche, le filtre repliable, les statuts, les notifications et les états vides. Les tables, la palette et les confirmations sont à vérifier dans les écrans réels, où les rôles et la navigation ont un effet.
