# Inventaire physique · Scanner

L’écran de gestion accepte un code CineVault imprimé, un UUID ou un EAN-13. La zone silencieuse du QR occupe quatre modules. Le QR encode uniquement l’identifiant de la copie dans le format CINEVAULT:COPY:UUID. Les copies anciennes restent identifiables sans édition. L’EAN retourne des éditions et invite au choix de l’exemplaire dans la fiche.

La lecture libre ou caméra passe par le même formulaire. Le clic sur « Lire avec la caméra » demande le média vidéo en contexte sécurisé. Après lecture le flux est arrêté et le code reste à valider. Arrêter, quitter la page ou recevoir une fin de flux libère les pistes. La saisie clavier reste disponible. Le navigateur ne transmet aucune image à l’API.

Le QR est généré avec qrcodegen 1.8.0, MIT. La détection caméra privilégie BarcodeDetector si le navigateur expose QR et EAN-13. Dans les autres navigateurs qui ouvrent effectivement une caméra, le clic charge @zxing/browser 0.2.1 depuis le même hôte. Le bundle distribué inclut le moteur ZXing. Les licences sont dans app/static/vendor. SHA-256 du bundle d’origine 066bc34edfcdd4a33f0964aeec967752a0dea1ccaf36e58e319ac9fcb5070f6a. [qrcodegen](https://pypi.org/project/qrcodegen/1.8.0/) · [ZXing Browser](https://github.com/zxing-js/browser)

L’API relit rôle, association, état et prêt actif. Une réservation relève de l’œuvre jusqu’à attribution. La consultation d’un résultat ou de la confirmation de retour ne fait pas de mutation de circulation. Le retour explicite utilise les validations serveur existantes et la version du prêt.
