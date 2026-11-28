# CineVault Studio

La vue de gestion organise le travail autour des échéances, des demandes de prêt, des réservations et des prêts actifs. Chaque ligne présente le nombre renvoyé par l’API et un lien vers le parcours correspondant. Les retards font partie des prêts actifs. Leur lien mène aux prêts actifs, où chaque prêt en retard est signalé textuellement.

Le fonds physique associe un compteur lisible à une jauge de disponibilité. Les exemplaires réservés à la file et les exemplaires abîmés restent des indicateurs distincts. Le détail natif expose les ventilations par support et par genre. L’historique reste accessible sous les files, après les liens de travail.

## Décision de conception

Les prototypes « Files de travail » et « Indicateurs » ont utilisé les mêmes données fictives. À 390 × 844 px, les files affichent trois destinations sans défilement contre deux dans la composition par cartes. À 1 440 × 960 px, leur lien d’inventaire apparaît 238 px plus haut. La version intégrée conserve la structure des files, compacte les libellés et reprend la ventilation existante de CineVault.

Le conteneur élargit les lignes et rapproche le fonds dès que l’espace intérieur le permet. La police de titrage relie l’espace au catalogue. Les surfaces claires et l’accent violet restent réservés au poste de gestion. Les états sont exprimés en texte, avec des cibles clavier et tactiles d’au moins 44 px pour les actions.

## Contrat et limites

`GET /mon-espace?scope=all` reste soumis au contrôle serveur des rôles et envoie la requête de statistiques existante. Les liens réutilisent les vues authentifiées de prêts, réservations et inventaire. Les validations, annulations et retours gardent leurs formulaires et contrôles serveurs. Une réponse historique sans agrégats de circulation continue d’afficher le fonds. Un total nul affiche l’état vide sans jauge.

La vue n’ajoute aucune requête API ni dépendance. Le parcours membre garde sa présentation et ses données de compte. Les agrégats de gestion ne présentent aucune collection privée d’un autre utilisateur.

## Qualification

Les tests Flask couvrent la garde membre, la vue gestionnaire, les liens et l’absence de formulaire dans Studio, la réponse sans agrégats de gestion et l’inventaire vide. Le contrôle Chromium avec API simulée vérifie le rendu du vrai gabarit, le reflow de 320 à 1 440 px, Tab et Maj+Tab, les tailles de cible et l’ouverture de la répartition. La qualification JSON et MongoDB du candidat s’effectue séparément.
