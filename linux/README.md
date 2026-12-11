# uCASTING pour Ubuntu

Co-auteur du portage Ubuntu : **ChatGPT (OpenAI) — GPT-6, via Codex**, avec Yves. Projet amont : Starbudweiser & Claude Code (Anthropic).

Version locale **2.9.0-linux.5**, issue du tag officiel **v2.9.0** (`7adbd8ac5f32359ec31238d0ca37d101a8dc0978`). Le dépôt Git conserve tout l’historique amont ; les distants sont `upstream` (officiel) et `origin` (fork public yves-lndm/uCASTING). Branche : `ubuntu/2.9.0`.

## Lancer sur Jupiter

Après l’installation locale : menu des applications **uCASTING**, ou :

```bash
/home/yves/.local/bin/ucasting
```

Depuis les sources :

```bash
cd /home/yves/Projets/uCASTING
./linux/ucasting-launch
```

Aucun service HTTP n’est ouvert. Interface native Qt/PySide6 dans un environnement privé pour l’interface ; Python 3.12 privé pour Qwen/PyTorch. Les données sont dans `~/.local/share/ucasting/` (`projects.json`, `voices.json`, `favorites.json`, `audio/`). La variable `UCASTING_DATA` permet un autre dossier. Le moteur, les bibliothèques CUDA privées et les modèles sont dans `/home/yves/Projets/uCASTING/.runtime` pour cette installation. Environ 15 Go après les deux modèles. Ne pas supprimer ce dossier tant que le lanceur installé l’utilise.

Parcours : Nouveau projet → choisir un dossier cible → Ajouter un personnage → enregistrer nom, rôle et répliques → sélectionner une voix → Écouter/créer extrait → Attribuer → Exporter casting.json. Les extraits sont créés à la demande ; les 600 recettes ne sont pas prétéléchargées. Le premier calcul d’une recette crée un timbre ; les générations suivantes clonent cet extrait pour le conserver. L’export comporte des chemins absolus ; copier les audios et adapter les chemins si le casting est transféré à une autre machine.

L’onglet clonage accepte une référence locale, début/durée, langue et transcription exacte. Une confirmation des droits est requise. L’écoute utilise ffplay. Le mode **Fidèle · Qwen** conserve le timbre de référence sans imposer d’émotion. Le mode **Expressif · VoxCPM2** applique le choix Joyeux, Triste, En colère, Fatigué, Murmuré ou Enthousiaste, ainsi que la consigne complémentaire. Il conditionne la génération sur votre extrait ; le timbre, l’accent et l’intensité du jeu peuvent varier légèrement. La consigne et le moteur de jeu sont conservés dans le casting.

## Fonctionnalités

| Fonction                                                                                                                                | État                                                                                                                            |
| :-------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------ |
| Projets, personnages, rôles, répliques, suppression de personnage                                                                       | Porté                                                                                                                           |
| Import `mcasting-project/1`, identifiants stables, fusion sans effacer le casting, dry-run MCP                                          | Porté                                                                                                                           |
| Répliques multilingues, export du projet et `mcasting/1`                                                                                | Porté ; structure comparée au code amont, pas de test dans une application macOS                                                |
| 600 recettes amont, filtres, favoris, extraits et écoute                                                                                | Porté ; cartes et formes d’onde réelles, générations à la demande                                                               |
| VoiceDesign, génération locale et conservation du timbre par clonage Base                                                               | Testé sur la RTX 5080, PyTorch 2.10.0+cu128, capacité 12.0, vrai calcul CUDA                                                    |
| Import, découpage et remplacement d’une référence vocale (v2.9.0), transcription automatique Whisper ou manuelle, clonage               | Porté et testé avec une voix synthétique de test ; identité et casting conservés lors du remplacement                           |
| Dix langues de Qwen                                                                                                                     | Disponibles ; français testé, autres langues non qualifiées acoustiquement                                                      |
| MCP stdio                                                                                                                               | 23 outils de projet/casting, transcription et base de répliques ; noms et paramètres compatibles pour cette sélection           |
| Base de répliques SQLite/FTS5, Inbox `mcasting-inbox/1`, recherche, attribution, suppression et JSON/CSV                                | Portés ; tests de bout en bout avec audio synthétique, sans connexion réelle à mTALKIE                                          |
| Effets de créatures                                                                                                                     | 15 préréglages amont via leurs équivalents FFmpeg ; robot testé en audio, rendu différent des unités Apple pour certains effets |
| Bibliothèque en lot, pause/reprise, classement des voix clonées, réglages des langues et notes                                          | Portés ; tests de logique et parcours Qt                                                                                        |
| Transcription automatique Whisper et émotions VoxCPM2                                                                                   | Portés et testés sur CUDA ; référence synthétique française                                                                     |
| Import URL et écoute du découpage                                                                                                       | Portés via yt-dlp et FFmpeg ; téléchargement HTTP audio et découpage réellement testés, sites vidéo externes non qualifiés      |
| Autres moteurs optionnels, SFX génératifs, cloud, analyse des personnages par LLM, comparaison de moteurs et quatre langues d’interface | Restent à porter/qualifier ; voir PARITY.md, interface française                                                                |

Le serveur MCP se lance avec `/home/yves/.local/bin/ucasting-mcp`. Outils disponibles : `get_import_guide`, `import_project`, `export_project`, `list_projects`, `list_languages`, `create_project`, `add_characters`, `list_characters`, `search_voices`, `set_casting`, `unset_casting`, `preview_voice`, `transcribe_audio`, `write_casting`, `set_project_languages`, `update_voice`, `list_line_sources`, `search_lines`, `get_line`, `assign_line`, `unassign_line`, `process_inbox`, `generate_sfx`. `import_project` accepte `project_json` ou `path`. Il n’est pas enregistré automatiquement dans un client externe.

## Reproduire l’installation

Prérequis Ubuntu : Python 3, FFmpeg/ffplay, yt-dlp (liens web), OpenSSL, Git, uv ; pilote NVIDIA fonctionnel pour CUDA. Le SoX externe est optionnel pour les parcours validés ; qwen-tts affiche un avertissement si son exécutable est absent. Aucun flash-attn n’est nécessaire : l’inférence utilise SDPA.

```bash
./linux/scripts/install-engine.sh
./linux/scripts/install-ui.sh
./linux/scripts/install-emotion.sh
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
PYTHONPATH=linux .runtime/ui-venv/bin/python linux/tests/ui_smoke.py
python3 linux/scripts/gpu-smoke.py /tmp/mcasting-qualification
PYTHONPATH=linux python3 linux/tests/verify_update.py
python3 linux/scripts/install-desktop.py
```

`install-engine.sh` emploie les versions épinglées de requirements.lock et un venv privé. Pour placer tout le moteur ailleurs, définir `UCASTING_RUNTIME` à l’installation et au lancement. Le script d’installation desktop refuse d’écraser une version déjà installée. Les modèles et leurs révisions sont épinglés dans models.json ; téléchargements Hugging Face séparés des caches des autres applications. Aucun chemin de M-22 Outpost ou de ComfyUI n’est modifié.

## Architecture et adaptation Apple

`Sources/`, `build_app.sh`, l’historique et la documentation amont sont conservés. Le script amont compile deux binaires pour `arm64-apple-macos15`, construit un bundle `.app`, emploie `codesign` et installe une interface SwiftUI/AppKit. L’audio dépend d’AVFoundation et d’`afconvert`, la détection de langue de NaturalLanguage, les secrets de Security/Keychain. MLX et les modèles convertis Apple sont remplacés par l’API officielle PyTorch Qwen et les poids officiels. FFmpeg remplace la préparation audio Apple. Le verrou `flock` de calcul et les écritures JSON atomiques sont conservés dans le port Python. App et MCP partagent le même stockage, avec verrou de lecture/modification/écriture.

`linux/ucasting/catalog.py`, `core.py` et `mcp.py` traduisent les recettes, modèles et contrats métier amont. `extract_catalog.py` reprend automatiquement les constantes et les textes de langues depuis les sources officielles. L’interface native est une nouvelle implémentation Ubuntu ; le Swift métier ne peut pas être compilé tel quel sans ses modules Apple. Voir THIRD_PARTY.md pour l’audit des licences.

## Publication et mises à jour

Compte GitHub vérifié : `yves-lndm`. Fork public autorisé : https://github.com/yves-lndm/uCASTING. La publication porte exclusivement sur ce dépôt mCASTING et ses archives Linux. Les autres projets locaux ne sont jamais montés dans le builder, ni inclus dans les uploads.

- `check-upstream.py` détecte les releases stables par l’API publique, sans pousser.
- `rebase-upstream.sh` fusionne le tag dans un checkout jetable. Tout conflit interrompt le travail. Les empreintes des contrats métier dans upstream-contracts.json bloquent la qualification si le comportement amont change : adapter et relire le port avant de les actualiser. Aucun choix automatique ours/theirs.
- Le workflow `.github/workflows/linux-release.yml` utilise le runner du seul dépôt mCASTING (`self-hosted, Linux, X64, ucasting-cuda`), l’environnement `linux-release` et son secret Ed25519 `RELEASE_SIGNING_KEY`. Il est déclenché par horaire ou manuellement, sans déclencheur de pull request. Sur Jupiter, `ucasting-runner.service` exécute le runner dans un sandbox Bubblewrap : seuls le runner, son checkout mCASTING, un moteur CI privé, les modèles mCASTING et les bibliothèques système/CUDA sont accessibles. Les autres projets, la session GitHub personnelle, la clé privée de signature et ComfyUI sont inaccessibles. Xvfb est extrait dans un dossier privé ; aucun paquet système n’a été changé. Le workflow fusionne, teste l’interface, l’export, CUDA, VoiceDesign et le clonage, puis crée une archive déterministe. Aucun échec de fusion, compilation Python, test ou synthèse ne permet la publication. Le diff amont est conservé pour inspection. Après la validation initiale du dépôt par Yves, le job de publication signe le manifeste et publie automatiquement les builds qui ont passé tous les contrôles. Les changements de contrats métier bloqués demandent une adaptation du port et une nouvelle qualification.
- `update.py` vérifie la signature avec une clé publique locale approuvée, le hash de l’archive, la qualification, le format et la version. Il refuse les archives dangereuses et rejoue les tests avant activation. Installation dans un nouveau dossier versionné, remplacement atomique de `current`, conservation de `previous`. Les fichiers de données et le venv restent séparés. Un changement du verrou des dépendances bloque l’activation automatique : il faut alors préparer un nouveau moteur isolé, le qualifier localement et conserver l’ancien moteur pour le retour arrière.
- `systemd/ucasting-update.{service,timer}` et `update-config.example.json` sont prêts. Sur Jupiter, le timer est activé une fois la publication du premier build réel signé vérifiée. Le dépôt public permet les mises à jour sans identifiant GitHub dans le service d’installation. La clé publique approuvée est dans `~/.config/ucasting/release-public.pem`.

Activation après validation : installer la clé publique dans `~/.config/ucasting/release-public.pem`, renseigner le dépôt et `enabled: true` dans `~/.config/ucasting/update.json`, copier les deux unités dans `~/.config/systemd/user/`, puis `systemctl --user daemon-reload` et `systemctl --user enable --now ucasting-update.timer`. La clé privée reste dans la configuration privée de Yves (hors projet, permissions 600) et dans le secret de publication GitHub ; le runner isolé ne peut pas y accéder. Ne pas utiliser la clé temporaire des tests.

Retour arrière après une mise à jour :

```bash
python3 ~/.local/share/ucasting/app/current/linux/scripts/update.py rollback \
  --root ~/.local/share/ucasting/app
```

Les deux versions sont conservées ; les données ne sont pas rétrogradées automatiquement. Toute future migration de données devra disposer d’une sauvegarde et d’un test de compatibilité avant publication.

## Vérifications réellement exécutées

Les résultats de la session sont dans `linux/evidence/` : tests unitaires/contrats, interface Qt affichée sur l’écran de Jupiter, aller-retour du casting, calcul matriciel CUDA réel, génération française VoiceDesign, clonage Base et parcours audio complet via les callbacks d’interface (lecture ffplay incluse). `update.json` consigne le test hors ligne de deux installations signées par une clé temporaire, conservation de la précédente, retour arrière, refus de signature/hash invalides et de traversée de chemins, archive reproductible. Aucune fausse release publique n’a été créée. Les fichiers WAV d’essai restent locaux et sont exclus de Git et des archives distribuées.

Audit v2.9.0 : l’ajout amont concerne la suppression, après confirmation et sous verrou de calcul, des modèles optionnels MLX. Les modèles optionnels MLX ne sont pas employés par uCASTING. Les deux modèles Qwen officiels et les formats de projet/casting restent inchangés ; leur qualification CUDA et Qt est rejouée.

## Installation validée sur Jupiter

La release initiale `linux-2.9.0-linux.1` a passé la qualification GitHub, a été signée et a été installée depuis les assets publics après vérification Ed25519 et SHA-256. Lors de cette première installation, `current` pointait vers `2.9.0-linux.1` et `previous` vers `2.8.0-linux.4`. Le menu affiche **uCASTING** ; les lanceurs sont `~/.local/bin/ucasting` et `~/.local/bin/ucasting-mcp`. Les anciens noms de commandes restent des alias de compatibilité.

Les services utilisateur `ucasting-runner.service` et `ucasting-update.timer` sont actifs. La reconstruction est planifiée chaque jour à 06:21 UTC ; le contrôle des mises à jour de Jupiter est quotidien, avec un décalage aléatoire. Le contrôle manuel du service a retourné `Already current` et un statut de réussite. Les changements de contrats métier ou de dépendances non qualifiés bloquent la publication ou l’installation.

Preuves : `evidence/github-qualification.json`, `evidence/final-install.json`, `evidence/validation.json` et captures `evidence/ucasting-*.png`.

## Transcription automatique et émotions

Dans **Cloner une voix**, choisir le fichier et l’intervalle puis **Transcrire l’extrait**. Whisper large-v3-turbo détecte la langue et remplit le texte, qui reste modifiable. L’option **Transcrire automatiquement si le texte est vide** permet aussi l’ajout direct d’une voix sans saisie manuelle. Relire les mots reconnus avant un usage final.

Dans le casting ou la fiche de voix, sélectionner **Expressif · VoxCPM2**, choisir une émotion et lancer la génération. Une consigne libre peut compléter le préréglage. Le mode Fidèle reste disponible pour privilégier la stabilité du timbre. L’export `mcasting/1` garde ses clés usuelles ; `acting_model` vaut `openbmb/VoxCPM2` quand le personnage est configuré en Expressif. Un consommateur externe doit disposer de ce moteur pour rejouer l’interprétation.

Whisper utilise le moteur PyTorch déjà privé. VoxCPM2 dispose d’un venv séparé et versionné dans `.runtime/emotion-envs/<empreinte-du-verrou>` ; les anciens environnements sont conservés pour permettre un retour arrière. Les poids Whisper (MIT) et VoxCPM2 (Apache-2.0) sont épinglés dans models.json et ne sont pas redistribués.

La qualification inclut la transcription française, deux rendus Joyeux/Triste d’une même phrase et d’une même référence avec la même graine, puis la reconnaissance du texte des deux rendus. Cela vérifie le routage des émotions, la production audio, la conservation du texte et la variation du rendu ; cela ne constitue pas une garantie subjective d’identité vocale ou d’interprétation pour chaque voix.

## Répliques et correctif de défilement — linux.4

**Répliques** : importer un JSON/CSV exporté par mCASTING ou le `manifest.json` d’un paquet `mcasting-inbox/1`. La boîte locale `~/.local/share/ucasting/Inbox/<paquet>/` est surveillée toutes les quatre secondes. Déposer les paquets sous un nom commençant par un point, puis les renommer une fois complets. Paquets invalides : `Inbox/failed/<paquet>/error.txt`. Les paquets de type `voice` rejoignent aussi la bibliothèque. Les chemins relatifs sont vérifiés, les liens et sorties de dossier refusés. Aucun audio provenant des captures n’est livré.

La recherche combine préfixes sans accents, source, personnage, langue, durée et étiquettes. **Attribuer** choisit projet/personnage et texte original ou inspiration adaptée. La fiche du personnage affiche ces attributions : écouter l’original, dire le texte avec sa voix, retirer l’attribution. Les snapshots `assigned_lines` et leurs provenances sont conservés dans le projet et `casting.json`. Retirer une source ne casse pas ses attributions existantes. Les audios restent conservés dans `lines/` pour ces références et pour les retours arrière ; la suppression ne libère donc pas automatiquement tout leur espace disque.

Les exports JSON/CSV portent sur tous les résultats du filtre, même au-delà de la page affichée. La base SQLite/FTS5 utilise le schéma amont ; la copie directe d’une base Mac et la réécriture de ses chemins audio n’ont pas été testées. Utiliser les paquets ou les exports JSON/CSV.

Dans le casting, sélectionner un personnage ou une voix conserve la position des panneaux et l’ordre du catalogue. Un test Qt avec 40 personnages vérifie les ascenseurs de personnages, de voix et de fiche, y compris après un changement de focus.

L’icône du lanceur est désormais une copie exacte de l’icône officielle MIT de mCASTING (micro blanc sur fond orange). Les mentions Starbudweiser restent dans LICENSE et THIRD_PARTY.md. Les données utilisateur restent séparées de chaque version installée.

### Installation de linux.4 sur Jupiter

La release signée `linux-2.9.0-linux.4` (commit `8d2769263617c19e538b5611ef4f0127344f2670`, qualification GitHub `48695736284`) est installée depuis GitHub : Ed25519 et SHA-256 vérifiés, `current` = linux.4 et `previous` = linux.3. Les 31 tests unitaires, le parcours Qt avec 40 personnages sans saut de défilement, l’Inbox et l’export, Qwen/Whisper/VoxCPM2 sur CUDA et le rendu d’effet robot ont passé la qualification. Le parcours Qt et la liste des 23 outils MCP ont été rejoués depuis la version installée. Les services de reconstruction et de mise à jour restent actifs ; un contrôle du service de mise à jour retourne un statut de réussite. L’icône installée est identique au PNG officiel. Fermer puis rouvrir l’application pour charger les nouveaux écrans ; la fenêtre existante n’a pas été fermée automatiquement.

Preuves : `evidence/lines-final-install.json`, `lines-github-qualification.json`, `lines-installed-ui.json`, `lines-validation.json`, `lines-update.json` et captures `ucasting-lines-new.png`/`ucasting-casting-new.png`. Les poids et audios d’essai restent exclus de la publication.

## Nouveaux moteurs et ComfyUI — linux.5

Chatterbox V3 et OmniVoice sont disponibles comme moteurs de répliques, avec des environnements séparés, des poids épinglés et une qualification CUDA française. Leurs générations sont vérifiées par reconnaissance Whisper et export `acting_model`. Le pont ComfyUI ajoute quatre nœuds audio qui appellent ces mêmes moteurs sans installer de dépendances dans ComfyUI. Les détails, workflows, limites Fish/SFX et conditions d’accès sont dans [OPTIONAL_ENGINES.md](OPTIONAL_ENGINES.md).

### Installation de linux.5 sur Jupiter

La release signée `linux-2.9.0-linux.5`, source `875f4c85ca63b13695f81045157dd1a9fc1c9c49`, a passé la qualification GitHub `48773344082` puis a été téléchargée, vérifiée et activée. `current` pointe vers linux.5, `previous` vers linux.4. Les tests de la version installée et les 23 outils MCP ont été vérifiés. Le pont ComfyUI correspond exactement au module livré ; sa configuration pointe vers le lien stable `app/current`. Les poids des quatre moteurs supplémentaires sont présents, SFX après activation de l’accès HF ; seul Fish reste non qualifié en génération faute de VRAM pour son déploiement officiel.

35 tests unitaires, parcours Qt, reconnaissance après clonage Chatterbox/OmniVoice, bruitage SFX stéréo 44,1 kHz et exports ont passé. Huit graphes réels ComfyUI ont été exercés : quatre moteurs de clonage, deux créateurs de voix, Whisper et SFX. Le serveur privé de qualification 8199 a été arrêté ; aucune instance utilisateur n’a été fermée. Le Python/PyTorch ComfyUI (2.14.0+cu130) est conservé. Le runner ne monte que le sous-dossier `huggingface/hub`, jamais les fichiers de connexion HF, et partage le verrou de calcul uCASTING pour les tests de génération. Les services de reconstruction et de mise à jour restent actifs.

Preuves : `evidence/optional-final-install.json`, `optional-github-qualification.json`, `optional-validation.json`, `optional-comfy-*.json`. Les téléchargements, les environnements, les jetons et les fichiers audio ne sont pas publiés.
