# Contrôles de sécurité du Web

Le client de test Flask exerce les entrées Web de CineVault avec une API simulée. La validation interservices et la qualification de l’infrastructure sont suivies séparément.

| Contrôle | Attendu |
| --- | --- |
| Inspection et étiquettes d’exemplaire | Le visiteur et le membre reçoivent un refus. Le gestionnaire peut consulter la copie. Le droit est vérifié avant toute recherche d’inventaire. |
| Vue d’inventaire depuis la fiche | La consultation publique et l’inventaire de gestion utilisent des chemins séparés selon le rôle. |
| CSRF | Jeton exigé pour les mutations. Les anciens jetons cessent d’être valides après connexion ou changement de mot de passe. |
| CSP | La feuille de transition reçoit un hachage limité au catalogue et à la fiche. Les autres pages conservent la politique commune. |
| Politique caméra | L’accès caméra concerne les pages dédiées au scanner. |
| Données privées | Les pages partagées utilisent `no-store` en présence d’une session. Les appels sensibles sont limités au membre et les erreurs sont neutralisées côté HTML. |
| Cookie d’authentification | Une valeur mal formée est effacée sans interroger l’API et invalide l’ancien jeton CSRF. |

```bash
python -m pytest -q tests/test_delivery_security_contracts.py
```

La qualification de livraison complète ces tests avec le contrôle des rôles au niveau de l’API, le trajet TLS et la vérification des profils Docker, Swarm et de démonstration publique.
