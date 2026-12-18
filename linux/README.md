# uCASTING pour Ubuntu

Portage Ubuntu de mCASTING, sous licence MIT. Projet amont : Starbudweiser & Claude Code. Portage : Yves, avec ChatGPT (OpenAI) — GPT-6, via Codex. Les mentions d’origine sont conservées.

Version **2.10.0-linux.1**, issue du tag officiel **v2.10.0** (`61ea43b700e8894953e34bd61e2193fe3117551a`). L’historique amont est conservé. Le distant `upstream` désigne le dépôt officiel, `origin` le fork Ubuntu.

## Installation et lancement

Prérequis : Ubuntu x86_64, Python 3, Git, uv, FFmpeg/ffplay et OpenSSL. yt-dlp est nécessaire pour les liens audio/vidéo. CUDA requiert un pilote NVIDIA fonctionnel ; son utilisation est vérifiée par un calcul réel.

Depuis le dossier de votre choix :

```bash
git clone https://github.com/yves-lndm/uCASTING.git ucasting
cd ucasting
git remote add upstream https://github.com/starbudweiser/mCASTING.git
./linux/scripts/install-engine.sh
./linux/scripts/install-ui.sh
./linux/scripts/install-emotion.sh
./linux/ucasting-launch
```

Après installation desktop, utiliser le menu **uCASTING** ou `~/.local/bin/ucasting`. Le serveur MCP se lance avec `~/.local/bin/ucasting-mcp`. Pour créer les lanceurs depuis une version localement qualifiée : `python3 linux/scripts/install-desktop.py`.

Les données suivent les conventions XDG, par défaut `~/.local/share/ucasting/` ; `UCASTING_DATA` permet de choisir un autre dossier. Le moteur, les dépendances privées et les modèles sont placés par défaut dans `.runtime/` à la racine du dépôt. `UCASTING_RUNTIME` permet de choisir un emplacement persistant différent. Conserver ce dossier tant que les lanceurs installés l’utilisent. L’espace requis dépend des modèles téléchargés ; les poids ne sont pas inclus dans le code ou les archives applicatives.

## Réutiliser des modèles locaux

Par défaut, uCASTING conserve son cache Hugging Face privé. Pour partager des poids PyTorch existants, définir `UCASTING_MODEL_DIR` dans l’environnement de lancement de Qt et du serveur MCP. Choisir un dossier de confiance, par exemple le dossier `hub` d’un cache Hugging Face.

```bash
export UCASTING_MODEL_DIR="$HOME/.cache/huggingface/hub"
./linux/ucasting-launch
```

Qwen VoiceDesign, Qwen Base, Whisper et VoxCPM2 reconnaissent les instantanés Hugging Face aux révisions de `linux/models.json` et les sous-dossiers portant le nom du dépôt sans son organisation, par exemple `whisper-large-v3-turbo`. **Modèles et réglages** affiche le chemin détecté selon les tailles des fichiers. Les empreintes SHA-256 sont vérifiées avant utilisation. Une empreinte incorrecte bloque le calcul. En l’absence de dossier complet, le moteur utilise son cache privé et peut télécharger les poids manquants si le réseau est autorisé.

Le dossier partagé ne reçoit aucun téléchargement de uCASTING. **Supprimer** est réservé aux caches privés créés et marqués par le gestionnaire de téléchargement. Les caches antérieurs sans marqueur restent utilisables. Les poids MLX du Mac ne sont pas compatibles.

## Utilisation

Créer un projet, choisir son dossier de destination, ajouter des personnages puis écouter et attribuer des voix. **Écrire casting.json** exporte au format `mcasting/1`. L’import et l’export de projets utilisent `mcasting-project/1`, avec identifiants stables, fusion et conservation des attributions. Les chemins audio du casting sont absolus : copier les fichiers et adapter ces chemins lors d’un transfert vers un autre ordinateur.

Les commandes **Pause / Reprendre** et **Arrêter**, dans la barre du bas, pilotent la lecture depuis tous les écrans. La reprise conserve la position ; choisir un nouvel extrait démarre celui-ci au début.

Pour ajouter un texte à un personnage existant : sélectionner le projet et le personnage dans **Casting**, ouvrir **Fiche**, ajouter une ligne dans **Répliques · une par ligne**, puis **Enregistrer**. Pour le faire dire, ouvrir **Choisir une voix**, saisir ce texte dans **Réplique à écouter**, choisir la langue et le moteur, puis **Générer la réplique**. La génération seule ne rajoute pas automatiquement le texte à la fiche ni l’audio à la base de répliques.

La bibliothèque comprend les 600 recettes amont, des filtres, favoris et échantillons créés à la demande. Sa génération par lots peut être mise en pause et reprise. Le clonage accepte un fichier local ou un lien, un intervalle et une transcription exacte. Whisper peut reconnaître le texte et la langue ; la transcription reste modifiable.

Lors de la création d’une voix ou dans **Voix clonées → Modifier la fiche**, renseigner si nécessaire **Personne clonée** et **Comédien de doublage**. Les deux noms sont recherchables. Remplacer l’audio conserve la fiche. Dans le MCP, `update_voice` accepte `person` et `dubber`. Omettre un champ conserve sa valeur, envoyer une chaîne vide l’efface. `search_voices` les renvoie pour les clones. Ces noms restent dans la bibliothèque et ne sont pas ajoutés aux exports de projet ou de casting.

Dans **Bibliothèque de voix** ou **Voix clonées**, le mode **Automatique** des essais privilégie Fish si un serveur local configuré annonce Drama 3 et que la langue est compatible, puis Chatterbox, Qwen et OmniVoice selon leur disponibilité. Le moteur choisi dans **Casting** reste prioritaire pour les répliques du personnage. VoxCPM2 combine la consigne avec les indices de ponctuation. Chatterbox renforce le jeu pour une exclamation ou une consigne. Fish utilise des balises par phrase et respecte les balises déjà écrites.

Dans **Modèles et réglages**, **Vider le cache des essais** affiche le nombre de fichiers et leur taille. Après confirmation, seuls les essais temporaires de la bibliothèque et les préécoutes du serveur MCP sont effacés. Les prises de casting, les voix, les extraits enregistrés et les anciens fichiers sans catégorie restent conservés.

**Fidèle · Qwen** privilégie le timbre de référence. **Expressif · VoxCPM2** ajoute une émotion et une consigne de jeu, avec un timbre susceptible de varier légèrement. **Chatterbox V3** et **OmniVoice** proposent d’autres rendus de clonage. Le choix du moteur est conservé dans le casting. Les moteurs supplémentaires et le pont ComfyUI sont décrits dans [OPTIONAL_ENGINES.md](OPTIONAL_ENGINES.md).

| Fonction                                                          | État                                                                                               |
| :---------------------------------------------------------------- | :------------------------------------------------------------------------------------------------- |
| Projets, personnages, rôles, notes, langues et import/export      | Disponibles et testés                                                                              |
| Bibliothèque, filtres, favoris, échantillons, génération par lots | Disponibles ; lot complet de 600 voix non exécuté pendant la qualification                         |
| Qwen VoiceDesign/Base, Whisper, VoxCPM2                           | Génération et transcription françaises testées sur CUDA                                            |
| Chatterbox V3 et OmniVoice                                        | Clonage français CUDA, reconnaissance Whisper et export testés                                     |
| Stable Audio 3 Small SFX                                          | Bruitage CUDA stéréo 44,1 kHz, association au personnage et export testés                          |
| Fish Drama 3                                                      | Connecteur local disponible ; déploiement officiel trop volumineux pour une carte de 16 Go de VRAM |
| Répliques SQLite/FTS5, Inbox, recherche, attribution, JSON/CSV    | Disponibles ; paquets synthétiques testés, échange réel avec mTALKIE non testé                     |
| Effets de créatures                                               | 15 préréglages via les équivalents FFmpeg amont ; rendu pouvant différer des unités Apple          |
| MCP                                                               | 23 outils de projet, casting, transcription, répliques et SFX                                      |
| ComfyUI                                                           | Quatre nœuds, huit graphes réels qualifiés, dépendances isolées                                    |
| Autres fonctions Mac                                              | Écarts et limites suivis dans [PARITY.md](PARITY.md)                                               |

Le français est qualifié acoustiquement. Les 23 langues du catalogue sont proposées selon le moteur choisi ; Qwen reste limité à ses dix langues. Les autres langues nécessitent des essais adaptés à leur usage.

## Répliques et Inbox

Importer un export JSON/CSV ou le `manifest.json` d’un paquet `mcasting-inbox/1`. L’Inbox se trouve dans le dossier de données de l’application, sous `Inbox/<paquet>/`, et est surveillée toutes les quatre secondes. Écrire les paquets sous un nom commençant par un point, puis les renommer une fois complets. Les erreurs sont consignées dans `Inbox/failed/<paquet>/error.txt`.

La recherche combine préfixes sans accents, source, personnage, langue, durée et étiquettes. Une attribution conserve le texte original ou adapté, sa provenance et son audio dans `assigned_lines`. Retirer une source ne casse pas les attributions existantes. Les audios restent conservés pour ces références et pour les retours arrière ; leur espace disque n’est pas automatiquement libéré. Les exports portent sur tous les résultats du filtre, au-delà de la page affichée.

La copie directe d’une base Mac avec réécriture de ses chemins audio n’est pas qualifiée ; utiliser les paquets ou les exports JSON/CSV. Seuls les enregistrements et voix dont vous possédez les droits doivent être utilisés.

## Vérification

```bash
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
PYTHONPATH=linux .runtime/ui-venv/bin/python linux/tests/ui_smoke.py
python3 linux/scripts/gpu-smoke.py qualification
PYTHONPATH=linux python3 linux/tests/verify_update.py
python3 linux/scripts/audit-publication.py
```

La qualification couvre les contrats métier, le parcours Qt, la stabilité du défilement, l’import Inbox, l’export, un vrai calcul CUDA, les moteurs vocaux, la transcription et les bruitages. Les tests de mise à jour couvrent signature, checksum, extraction sûre, activation atomique et retour arrière. Les essais utilisent des données et voix synthétiques.

Les comptes rendus publics de `evidence/` sont anonymisés. Ils conservent les résultats, versions et révisions techniques, sans chemins personnels ni nom de poste. Les journaux bruts et les captures historiques ne sont pas nécessaires à l’utilisation de l’application et ne font pas partie des nouvelles publications. Captures de démonstration : [casting](evidence/ui-casting.png) et [répliques](evidence/ui-lines.png).

## Mises à jour signées

Le workflow du fork détecte les releases stables amont et reconstruit les adaptations Linux. Le contrôle des empreintes Swift s’exécute avant l’installation des moteurs, même lorsque le tag amont est déjà intégré. Les conflits, changements de contrats non relus, échecs de compilation ou de tests bloquent la publication. Le runner isolé ne dispose que du projet, de ses moteurs et du cache de modèles ; les fichiers de connexion Hugging Face et la clé privée de signature restent hors de son périmètre.

Les archives qualifiées sont signées avec Ed25519. L’installateur vérifie signature, checksum, plateforme, version et qualification, puis rejoue les contrôles avant de remplacer le lien `current`. La version précédente est conservée dans `previous`. Les données utilisateur et les environnements sont séparés des releases.

Pour installer le timer utilisateur, adapter `update-config.example.json` avec le dépôt et la clé publique approuvés. Les chemins `~` de cet exemple sont développés par l’installateur. Préparer un fichier privé `~/.config/ucasting/runtime.env` :

```ini
UCASTING_RUNTIME=/chemin/vers/le/runtime-persistant
```

Copier les unités `ucasting-update.service` et `ucasting-update.timer` dans votre dossier systemd utilisateur, puis activer le timer. Pour un runner de reconstruction, préparer séparément `~/.config/ucasting/runner.env` :

```ini
UCASTING_SOURCE=/chemin/vers/le/depot
```

La clé privée doit rester hors du dépôt. Le service d’installation utilise seulement la clé publique. Les changements de dépendances non qualifiés bloquent l’activation ou nécessitent la préparation d’un nouvel environnement privé versionné.

Retour arrière :

```bash
python3 ~/.local/share/ucasting/app/current/linux/scripts/update.py rollback \
  --root ~/.local/share/ucasting/app
```

Les fichiers de données ne sont pas rétrogradés automatiquement. Les fonctions introduites après la version restaurée peuvent ne plus être disponibles.

## Architecture et licences

Les sources Swift et l’historique officiel restent conservés. SwiftUI/AppKit, AVFoundation, MLX et la compilation `arm64-apple-macos15` sont remplacés, pour Ubuntu, par Qt/PySide6, FFmpeg et des moteurs PyTorch privés. Les formats et recettes métier sont réutilisés autant que possible. L’icône active reprend le PNG officiel sous MIT. Les conditions propres aux modèles et aux ressources sont détaillées dans [THIRD_PARTY.md](THIRD_PARTY.md).
