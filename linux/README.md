# mCASTING pour Ubuntu

Version locale **2.8.0-linux.4**, issue du tag officiel **v2.8.0** (`b4c447818e2d9375b2605932320c3e92ae22a58d`). Le dépôt Git conserve tout l’historique amont ; le seul distant est `upstream`. Branche : `ubuntu/2.8.0`.

## Lancer sur Jupiter

Après l’installation locale : menu des applications **mCASTING Ubuntu**, ou :

```bash
/home/yves/.local/bin/mcasting
```

Depuis les sources :

```bash
cd /home/yves/Projets/mCASTING-Linux
./linux/mcasting-launch
```

Aucun service HTTP n’est ouvert. Interface native Tk, Python système pour l’interface ; Python 3.12 privé pour Qwen/PyTorch. Les données sont dans `~/.local/share/mcasting-linux/` (`projects.json`, `voices.json`, `audio/`). La variable `MCASTING_DATA` permet un autre dossier. Le moteur, les bibliothèques CUDA privées et les modèles sont dans `/home/yves/Projets/mCASTING-Linux/.runtime` pour cette installation. Environ 15 Go après les deux modèles. Ne pas supprimer ce dossier tant que le lanceur installé l’utilise.

Parcours : Nouveau projet → choisir un dossier cible → Ajouter un personnage → enregistrer nom, rôle et répliques → sélectionner une voix → Écouter/créer extrait → Attribuer → Exporter casting.json. Les extraits sont créés à la demande ; les 600 recettes ne sont pas prétéléchargées. Le premier calcul d’une recette crée un timbre ; les générations suivantes clonent cet extrait pour le conserver. L’export comporte des chemins absolus ; copier les audios et adapter les chemins si le casting est transféré à une autre machine.

L’onglet clonage accepte une référence locale, début/durée, langue et transcription exacte. Une confirmation des droits est requise. L’écoute utilise ffplay. Le champ consigne de jeu est conservé dans le casting ; Qwen Base ne l’applique pas à la génération actuelle.

## Fonctionnalités

| Fonction | État |
| --- | --- |
| Projets, personnages, rôles, répliques, suppression de personnage | Porté |
| Import `mcasting-project/1`, identifiants stables, fusion sans effacer le casting, dry-run MCP | Porté |
| Répliques multilingues, export du projet et `mcasting/1` | Porté ; structure comparée au code amont, pas de test dans une application macOS |
| 600 recettes amont, filtres, extraits et écoute | Porté ; générations à la demande |
| VoiceDesign, génération locale et conservation du timbre par clonage Base | Testé sur la RTX 5080, PyTorch 2.10.0+cu128, capacité 12.0, vrai calcul CUDA |
| Import, découpage et remplacement d’une référence vocale (v2.8.0), transcription manuelle, clonage | Porté et testé avec une voix synthétique de test ; identité et casting conservés lors du remplacement |
| Dix langues de Qwen | Disponibles ; français testé, autres langues non qualifiées acoustiquement |
| MCP stdio | 13 outils de projet/casting ; noms et paramètres compatibles pour cette sélection |
| Base de répliques/Inbox/mTALKIE, effets de créatures et SFX | Non portés |
| Transcription automatique, import depuis URL, modèles optionnels, cloud/Keychain | Non portés |
| Favoris, comparaison A/B, émotions appliquées à l’audio, quatre langues d’interface | Non portés ; interface française |

Le serveur MCP se lance avec `/home/yves/.local/bin/mcasting-mcp`. Outils disponibles : `get_import_guide`, `import_project`, `export_project`, `list_projects`, `list_languages`, `create_project`, `add_characters`, `list_characters`, `search_voices`, `set_casting`, `unset_casting`, `preview_voice`, `write_casting`. `import_project` accepte `project_json` ou `path`. Il n’est pas enregistré automatiquement dans un client externe.

## Reproduire l’installation

Prérequis Ubuntu : Python 3 et Tk (`python3-tk`), FFmpeg/ffplay, OpenSSL, Git, uv ; pilote NVIDIA fonctionnel pour CUDA. Le SoX externe est optionnel pour les parcours validés ; qwen-tts affiche un avertissement si son exécutable est absent. Aucun flash-attn n’est nécessaire : l’inférence utilise SDPA.

```bash
./linux/scripts/install-engine.sh
PYTHONPATH=linux python3 -m unittest discover -s linux/tests -v
PYTHONPATH=linux python3 linux/tests/ui_smoke.py
python3 linux/scripts/gpu-smoke.py /tmp/mcasting-qualification
PYTHONPATH=linux python3 linux/tests/verify_update.py
python3 linux/scripts/install-desktop.py
```

`install-engine.sh` emploie les versions épinglées de requirements.lock et un venv privé. Pour placer tout le moteur ailleurs, définir `MCASTING_RUNTIME` à l’installation et au lancement. Le script d’installation desktop refuse d’écraser une version déjà installée. Les modèles et leurs révisions sont épinglés dans models.json ; téléchargements Hugging Face séparés des caches des autres applications. Aucun chemin de M-22 Outpost ou de ComfyUI n’est modifié.

## Architecture et adaptation Apple

`Sources/`, `build_app.sh`, l’historique et la documentation amont sont conservés. Le script amont compile deux binaires pour `arm64-apple-macos15`, construit un bundle `.app`, emploie `codesign` et installe une interface SwiftUI/AppKit. L’audio dépend d’AVFoundation et d’`afconvert`, la détection de langue de NaturalLanguage, les secrets de Security/Keychain. MLX et les modèles convertis Apple sont remplacés par l’API officielle PyTorch Qwen et les poids officiels. FFmpeg remplace la préparation audio Apple. Le verrou `flock` de calcul et les écritures JSON atomiques sont conservés dans le port Python. App et MCP partagent le même stockage, avec verrou de lecture/modification/écriture.

`linux/mcasting/catalog.py`, `core.py` et `mcp.py` traduisent les recettes, modèles et contrats métier amont. `extract_catalog.py` reprend automatiquement les constantes et les textes de langues depuis les sources officielles. L’interface native est une nouvelle implémentation Ubuntu ; le Swift métier ne peut pas être compilé tel quel sans ses modules Apple. Voir THIRD_PARTY.md pour l’audit des licences.

## Mises à jour préparées

Aucune écriture GitHub n’a été effectuée. `gh` n’est pas installé : aucun compte actif n’a pu être identifié. Propriétaire, visibilité et autorisation distante restent à valider.

- `check-upstream.py` détecte les releases stables par l’API publique, sans pousser.
- `rebase-upstream.sh` fusionne le tag dans un checkout jetable. Tout conflit interrompt le travail. Les empreintes des contrats métier dans upstream-contracts.json bloquent la qualification si le comportement amont change : adapter et relire le port avant de les actualiser. Aucun choix automatique ours/theirs.
- `automation/linux-release.yml` est un **workflow préparé, non activé**. Après validation GitHub, le placer sous `.github/workflows/`, configurer un runner de confiance CUDA (`self-hosted, Linux, X64, mcasting-cuda`), l’environnement `linux-release` et sa clé Ed25519 `RELEASE_SIGNING_KEY`. Le runner doit disposer d’uv, Tk, FFmpeg et xvfb. Le workflow fusionne, teste l’interface, l’export, CUDA, VoiceDesign et le clonage, puis crée une archive déterministe. Aucun échec de fusion, compilation Python, test ou synthèse ne permet la publication. Le diff amont est conservé pour inspection. Après la validation initiale du dépôt par Yves, le job de publication signe le manifeste et publie automatiquement les builds qui ont passé tous les contrôles. Les changements de contrats métier bloqués demandent une adaptation du port et une nouvelle qualification.
- `update.py` vérifie la signature avec une clé publique locale approuvée, le hash de l’archive, la qualification, le format et la version. Il refuse les archives dangereuses et rejoue les tests avant activation. Installation dans un nouveau dossier versionné, remplacement atomique de `current`, conservation de `previous`. Les fichiers de données et le venv restent séparés. Un changement du verrou des dépendances bloque l’activation automatique : il faut alors préparer un nouveau moteur isolé, le qualifier localement et conserver l’ancien moteur pour le retour arrière.
- `systemd/mcasting-update.{service,timer}` et `update-config.example.json` sont prêts. Sur Jupiter, la configuration installée reste `enabled: false` et aucun timer n’est activé tant que le dépôt et la clé publique ne sont pas validés. Un dépôt privé nécessitera aussi un accès de lecture authentifié : le téléchargeur préparé utilise actuellement les assets publics.

Activation après validation : installer la clé publique dans `~/.config/mcasting-linux/release-public.pem`, renseigner le dépôt et `enabled: true` dans `~/.config/mcasting-linux/update.json`, copier les deux unités dans `~/.config/systemd/user/`, puis `systemctl --user daemon-reload` et `systemctl --user enable --now mcasting-update.timer`. La clé privée appartient uniquement au secret de publication, jamais à Jupiter. Ne pas utiliser la clé temporaire des tests.

Retour arrière après une mise à jour :

```bash
python3 ~/.local/share/mcasting-linux/app/current/linux/scripts/update.py rollback \
  --root ~/.local/share/mcasting-linux/app
```

Les deux versions sont conservées ; les données ne sont pas rétrogradées automatiquement. Toute future migration de données devra disposer d’une sauvegarde et d’un test de compatibilité avant publication.

## Vérifications réellement exécutées

Les résultats de la session sont dans `linux/evidence/` : tests unitaires/contrats, interface Tk affichée sur l’écran de Jupiter, aller-retour du casting, calcul matriciel CUDA réel, génération française VoiceDesign, clonage Base et parcours audio complet via les callbacks d’interface (lecture ffplay incluse). `update.json` consigne le test hors ligne de deux installations signées par une clé temporaire, conservation de la précédente, retour arrière, refus de signature/hash invalides et de traversée de chemins, archive reproductible. Aucune fausse release publique n’a été créée. Les fichiers WAV d’essai restent locaux et sont exclus de Git et des archives distribuées.
