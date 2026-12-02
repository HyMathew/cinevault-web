# CineVault · Magnum Opus

## Chroma · Magnum Opus

Chroma associe une palette précalculée à l’empreinte des médias du démonstrateur. Les 60 affiches et 10 photogrammes éligibles produisent 70 règles de style. Le Spotlight et la fiche emploient le photogramme en priorité. La collection et le boîtier emploient l’affiche présente. Le fond du Spotlight accompagne la transition. Sous mouvement réduit, le nouveau fond est immédiat.

La couleur est réservée aux surfaces et aux accents éditoriaux. Les libellés et couleurs de circulation restent ceux de l’interface. Les médias absents, à faible couleur ou incompatibles utilisent une palette neutre. Le navigateur reçoit une feuille CSS locale sur les routes concernées en mode démonstration. La palette est résolue selon le contenu vérifié de l’image et ne dépend d’aucun style injecté dans le HTML.

The Final Cut rapproche le photogramme projeté et la notice de prêt dans un diptyque. Une palette bornée par image colore le fond éditorial. L’Atlas représente les effectifs et les lacunes du fonds. L’étagère privilégie les actions directes et réserve le boîtier en relief à une consultation explicite. Le Studio rassemble les files de travail et la disponibilité de l’inventaire.

Le [référentiel de départ](docs/design/FINAL_CUT_BASELINE.md) et le [système de mouvement The Final Cut](docs/design/FINAL_CUT_MOTION_SYSTEM.md) décrivent la progression.

## Héritage Director’s Cut

CineVault est une vidéothèque collaborative. Director’s Cut relie la découverte d’une œuvre, la consultation de ses exemplaires et sa place dans une collection. Cinémascope reste le point de référence pour la comparaison du produit.

## Composition

L’accueil place un film dans un cadre panoramique. Son titre et son synopsis reposent sur une zone sombre dédiée. Une ligne de sélection montre les titres disponibles et leur ordre. Le passage à un autre film change à la fois l’image, les crédits, la disponibilité et les actions. En largeur étroite, l’image précède le cartouche pour conserver la lisibilité et les contrôles.

Le catalogue reste centré sur les affiches et les filtres partagés. Explorer propose un autre parcours par décennies. Les groupes correspondent aux films de la page courante, et les ancres conduisent aux groupes réels. L’Atlas relationnel situe les œuvres liées sur une chronologie proportionnelle optionnelle ; les formes et la liste HTML rendent la relation explicite sans dépendre de la couleur. Une fiche rapproche l’affiche, le photogramme et la décision de prêt. Sous le dossier d’œuvre, une section identifiée situe les supports existants et chaque exemplaire réel.

La collection personnelle montre une couverture formée des affiches privées accessibles au membre et propose une étagère ou une liste. Les teintes de tranches distinguent les supports déclarés par le collectionneur. L’état de stock reste attaché au catalogue. Les commandes de modification et de retrait sont réunies sous les actions de la carte. Le tableau de bord membre donne accès à l’étagère et conserve les échéances, réservations et compteurs calculés par le serveur.

Le poste de gestion privilégie un fond clair et des rangées de comptes alignées. Le titrage Barlow Condensed et le même symbole établissent la continuité avec l’espace cinéma. Les commandes de rôle et de statut gardent leur libellé pour chaque compte. Sur mobile, elles reprennent une disposition verticale lisible.

## Identité

Barlow Condensed porte les titres et Instrument Sans la lecture des notices, la navigation et les commandes. L’encre cobalt et l’ivoire forment l’identité commune. Le Spotlight et la bibliothèque personnelle déclinent des tons plus chauds. L’accent vert clair reste associé aux actions et aux disponibilités existantes.

Les images du démonstrateur sont liées à des œuvres réelles et leurs crédits restent consultables. Les variantes WebP sélectionnées conservent les rapports de forme des originaux. La retouche de composition du titre « Accusée, levez-vous ! » est intégrée au point de départ.

## Contrats

Les pages restent rendues par Flask et Jinja. Toute action métier correspond à une requête existante et conserve les contrôles côté serveur. Le Spotlight et Explorer offrent des liens utilisables avec JavaScript indisponible. Les stocks, opérations, collections et comptes du démonstrateur sont identifiés dans l’interface.

Le [système visuel](docs/design/DESIGN_SYSTEM.md), le [système de mouvement](docs/design/MOTION_SYSTEM.md) et la [galerie de composants](docs/design/components.html) documentent la réalisation.
