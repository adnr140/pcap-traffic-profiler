# Mode d'emploi : refaire les 15 captures sur son PC (Windows)

Ce guide permet de refaire exactement le même protocole que la série A, sur un autre PC et un autre réseau.
Durée totale : environ 1 h 30 (30 min d'installation, 20 min de captures, 30 min d'analyse automatique).

## Ce qu'il faut avant de commencer

- Un PC Windows 10 ou 11 connecté en **Wi-Fi**.
- Un **téléphone** pour la visio, en **4G/5G avec le Wi-Fi coupé**.
- Environ 5 Go d'espace libre.
- Le lien de **la vidéo YouTube utilisée pour la série A** (demandez-le dans le groupe) : il faut la même vidéo.
- Ses initiales, par exemple `ER`. Elles servent à nommer les fichiers.

## 1. Installation (une seule fois)

1. Installer [Wireshark](https://www.wireshark.org/download.html) en laissant **Npcap** coché.
   Si l'installation semble bloquée, une fenêtre « Npcap Setup » attend derrière : faites Alt+Tab et acceptez.
2. Ouvrir **PowerShell** et installer Python et Git :
   ```powershell
   winget install -e --id Python.Python.3.12
   winget install -e --id Git.Git
   ```
3. **Fermer PowerShell et le rouvrir**, puis récupérer l'outil et vérifier qu'il marche :
   ```powershell
   cd $HOME
   git clone https://github.com/adnr140/pcap-traffic-profiler.git
   cd pcap-traffic-profiler
   py -3.12 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python -m pytest
   ```
   La dernière commande doit afficher `5 passed`.

## 2. Préparer le PC

Ces réglages évitent que d'autres applis ajoutent du trafic dans les captures.

- Mettre Windows Update en pause : *Paramètres → Windows Update → Suspendre pendant 1 semaine*.
- Dans Chrome : *Paramètres → Système*, décocher
  « Continuer à exécuter les applications en arrière-plan après la fermeture de Google Chrome ».
- Vider le dossier `C:\captures` s'il existe déjà (le script saute les captures déjà présentes).
- Couper le **RSC** (Receive Segment Coalescing) de la carte Wi-Fi. Sur certaines cartes (par exemple Intel
  Wi-Fi 6E AX211), Windows regroupe les paquets TCP reçus en blocs allant jusqu'à 64 Ko avant que Wireshark
  les voie : le nombre de paquets, leur taille et les temps inter-arrivées deviennent faux (le débit reste juste).
  Dans un PowerShell **administrateur** (clic droit sur PowerShell → *Exécuter en tant qu'administrateur*) :
  ```powershell
  Get-NetAdapterRsc -Name "Wi-Fi"
  Disable-NetAdapterRsc -Name "Wi-Fi"
  Get-NetAdapterRsc -Name "Wi-Fi"
  ```
  Après la deuxième vérification, `IPv4Enabled` et `IPv6Enabled` doivent valoir `False`.
  Une fois les captures finies, remettre le réglage d'origine : `Enable-NetAdapterRsc -Name "Wi-Fi"`.

Le script ferme lui-même avant chaque capture les applis qui parasitent la mesure
(Chrome, WhatsApp, Discord, Steam, OneDrive, iCloud, NVIDIA Overlay...). Enregistrez votre travail avant.

## 3. Les captures

Fermer Wireshark (le script utilise `tshark`, installé avec Wireshark), puis dans PowerShell :

```powershell
cd $HOME\pcap-traffic-profiler
powershell -ExecutionPolicy Bypass -File scripts\capture.ps1 -Initials ER
```

Remplacer `ER` par ses initiales. Le script demande d'abord le lien de la vidéo YouTube, puis enchaîne
les 15 captures de 60 s. Avant chaque capture, il indique quoi faire et attend **Entrée**.

| Scénario | Ce qui se passe pendant les 60 s | Ce que vous faites |
| --- | --- | --- |
| `repos` (×3) | Rien, c'est la mesure du bruit de fond | Ne touchez à rien |
| `web` (×3) | Le script ouvre wikipedia.org, lemonde.fr, github.com, amazon.fr et reddit.com, un toutes les 10 s, en navigation privée | Rien |
| `streaming` (×3) | Le script ouvre la vidéo YouTube | Réglez tout de suite la qualité sur **1080p** (roue dentée). Une pub au début est normale |
| `download` (×3) | Le script télécharge l'ISO d'Ubuntu et l'arrête à la fin | Rien |
| `visio` (×3) | Appel vidéo | Voir ci-dessous |

### La visio

Le script ne lance pas l'appel lui-même. Pour la série A, nous avons utilisé **Jitsi Meet**, qui ne demande pas de compte :

1. Sur le PC, ouvrir Chrome sur `https://meet.jit.si/projet-network-groupe4-<initiales>`, entrer un nom, allumer la caméra.
2. Sur le téléphone, **Wi-Fi coupé**, ouvrir le même lien et allumer la caméra.
3. Vérifier que les deux vidéos s'affichent sur le PC.
4. Mettre Chrome et PowerShell **côte à côte** (touche Windows + flèche gauche ou droite).
   L'onglet Jitsi doit rester **visible** : s'il est caché ou réduit, la vidéo s'arrête et la capture est vide.
5. Lancer seulement les visios :
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\capture.ps1 -Initials ER -Scenarios visio
   ```
6. Garder l'appel ouvert jusqu'à la fin des 3 captures.

Pour vérifier que l'appel passe bien : Gestionnaire des tâches (Ctrl+Maj+Échap) → *Performances* → *Wi-Fi*.
« Recevoir » doit être autour de 1 à 2 Mbit/s.

### Refaire un seul scénario

Supprimer les fichiers concernés dans `C:\captures`, puis relancer avec `-Scenarios`, par exemple :

```powershell
Remove-Item C:\captures\web_*_ER.pcapng
powershell -ExecutionPolicy Bypass -File scripts\capture.ps1 -Initials ER -Scenarios web
```

## 4. Analyser les captures

Toujours dans `pcap-traffic-profiler`, environnement activé :

```powershell
.venv\Scripts\activate
git pull
$env:Path += ";C:\Program Files\Wireshark"
$caps = (Get-ChildItem C:\captures\*.pcapng).FullName
$caps | ForEach-Object { python -m analyzer $_ -o "results\$([IO.Path]::GetFileNameWithoutExtension($_))" }
python scripts\aggregate.py results
python scripts\validate_with_tshark.py $caps -o results\validation_wireshark.csv
```

- L'analyse prend quelques secondes par capture, et 4 à 5 minutes pour chaque `download`.
- `aggregate.py` produit `all_captures.csv`, `by_scenario.csv` et `comparison.png`.
- `validate_with_tshark.py` compare l'outil avec Wireshark. La dernière ligne doit indiquer que toutes les valeurs sont identiques.

## 5. Partager les résultats

```powershell
Compress-Archive -Force results\* C:\captures\resultats_ER.zip
```

Envoyer `C:\captures\resultats_ER.zip` dans le dossier partagé du groupe.

- **Ne jamais mettre les fichiers `.pcapng` sur GitHub** : ils contiennent votre trafic personnel.
- Sur GitHub, seuls les résultats sans adresse IP sont publiés (`summary.json`, `protocols.csv`, `sizes.csv`, figures) :
  `flows.csv` et `rtt.csv` contiennent les adresses IP de votre réseau.
- Une fois les résultats partagés, vous pouvez supprimer les captures de `C:\captures`.

## Problèmes fréquents

| Problème | Solution |
| --- | --- |
| `python` ou `git` n'est pas reconnu | Fermer et rouvrir PowerShell après `winget install` |
| PowerShell refuse d'exécuter le script | Utiliser exactement `powershell -ExecutionPolicy Bypass -File ...` |
| `tshark introuvable` | Réinstaller Wireshark ; il doit être dans `C:\Program Files\Wireshark` |
| Interface « Wi-Fi » introuvable | Le script affiche la liste des interfaces : tapez le numéro de celle du Wi-Fi |
| Une capture `repos` contient beaucoup de QUIC | Chrome ou WhatsApp tournait encore : vérifier le Gestionnaire des tâches et refaire la capture |
| Les captures `visio` sont presque vides (environ 0,02 Mbit/s) | L'appel ne passait pas, ou l'onglet Jitsi était caché : refaire en suivant la section visio |
| Des paquets de plus de 1600 octets dans `sizes.csv` (surtout en `download`) | Le RSC était actif : le couper (section 2) et refaire les captures concernées |
| `Compress-Archive` : chemin du Bureau introuvable | Le Bureau est dans OneDrive : écrire le zip dans `C:\captures` comme ci-dessus |
