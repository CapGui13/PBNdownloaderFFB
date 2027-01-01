# Bridge → PBN · Bookmarklet FFB

Page d'installation : https://capgui13.github.io/PBNdownloaderFFB/

1. Afficher la barre de favoris (`Ctrl` + `Maj` + `B` sur Chrome/Windows).
2. Glisser **FFB → PBN** dans la barre. Si l'ancien favori est déjà installé, le remplacer une fois : son URL contient le code précédent, elle ne se met pas automatiquement à jour.
3. Ouvrir la page d'une donne FFB déjà affichée, puis cliquer le favori. Le fichier `.pbn` est demandé au navigateur directement, sans popup ni second clic. Selon les réglages de téléchargement du navigateur, un dialogue natif « Enregistrer sous » peut encore apparaître.

Le favori facultatif **FFB → PBN (aperçu)** conserve la fenêtre précédente, l'affichage du PBN, la copie et le bouton DD & Par. Aucune opération réseau n'est déclenchée par le favori de téléchargement : seules les informations déjà présentes dans la page affichée sont lues. L'incohérence de donneur/vulnérabilité, une zone absente et les cartes dupliquées/incomplètes annulent toujours l'export. Le contenu et les noms de fichier PBN sont inchangés.

## Recette locale

`CHROMIUM_PATH=/chemin/chromium python tests/test-bookmarklet.py` (Python avec Playwright). Fixtures HTML synthétiques, aucune connexion à la FFB et aucun accès à la base FFB. La recette vérifie les téléchargements réels, leurs noms et octets, les erreurs, l'absence de popup/accès réseau externe, et les fonctions de l'aperçu avec destinations externes interceptées. `--baseline` reproduit le comportement initial au commit `4337771fcfeba5c703849ecb14446597e23da55c` (le commit doit être présent dans le clone). Les dimensions mobiles sont simulées, pas de test sur un iPhone physique ou une session FFB réelle.
