# Produit CineVault

CineVault aide une communauté à partager une vidéothèque de films physiques. Un visiteur peut consulter les films, un membre peut tenir sa collection et demander un prêt, et un gestionnaire peut suivre les exemplaires et leur circulation.

The Final Cut introduit l’Atlas des décennies, une sélection de séance à partir de critères explicites, une consultation du boîtier associée aux supports déclarés et un poste Studio orienté vers les tâches de circulation. Dans le chantier Magnum Opus, Séance et Atlas utilisent les exemplaires réellement empruntables dans le format choisi. Les critères de durée excluent les titres dont la durée est inconnue.

Depuis **Séance** (`/seance`), la **Feuille de cabine** (`/seance/programme`) permet de choisir deux films distincts, de régler l’entracte de 0 à 20 minutes et d’inverser l’ordre. Le programme établi s’affiche avant les champs de modification. Un doublon affiche une erreur et conserve la saisie. Les deux durées connues du corpus servent à calculer le total, qui reste indéterminé si une durée manque. La sélection porte sur les 100 premiers titres par ordre alphabétique. L’impression utilise les styles du navigateur et l’ensemble du parcours se fait en lecture seule.

| Public | Tâche principale | Point d’entrée |
| --- | --- | --- |
| Visiteur | Chercher un film et comprendre sa disponibilité | Catalogue ou recherche rapide |
| Membre | Retrouver des titres enregistrés, des demandes, des échéances et des réservations | Collection et espace personnel |
| Gestionnaire | Ajouter les films et exemplaires, traiter les prêts et les retours | Inventaire et circulation |
| Administrateur | Filtrer les comptes et mettre à jour les rôles ou statuts | Annuaire |

La disponibilité distingue les exemplaires enregistrés, les exemplaires libres et ceux attribués à la file de réservation lorsque les données existent. Une disponibilité inconnue reste explicite. Les vues personnelles sont privées. Les statistiques de gestion agrègent l’activité sans dévoiler la collection d’un membre.

Director’s Cut fait de la vidéothèque physique un parcours de découverte. Le Spotlight permet de choisir le film mis à l’affiche. Explorer situe les œuvres dans le temps et la fiche distingue l’œuvre des supports et exemplaires enregistrés. Le membre retrouve ses entrées sur une étagère ou en liste, avec des couvertures composées des films réellement présents. Les sources de droits restent consultables. Les stocks, circulations, collections et comptes du corpus de démonstration sont temporaires et signalés.

La direction éditoriale est décrite dans [DESIGN.md](DESIGN.md). La [galerie de composants](docs/design/components.html) permet d’examiner les contrôles et leur focus en dehors des données applicatives.
