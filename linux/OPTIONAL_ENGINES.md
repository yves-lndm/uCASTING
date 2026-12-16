# Moteurs supplémentaires et partage avec ComfyUI

Les poids restent hors de Git et des archives. Chaque moteur utilise un environnement versionné distinct, avec PyTorch CUDA privé. Ni le Python ni les paquets de ComfyUI ne sont modifiés. Les autres projets ne font pas partie de cette intégration.

| Moteur                    | Utilisation                                        | Disponibilité                                                                                                         |
| :------------------------ | :------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------- |
| Qwen et VoxCPM2           | Voix fidèles, création de voix et émotions         | Disponibles dans uCASTING et via les nouveaux nœuds ComfyUI                                                           |
| Chatterbox multilingue V3 | Clonage dans 23 langues                            | Poids et environnement privés ; français qualifié sur CUDA                                                            |
| OmniVoice                 | Clonage et création de voix depuis une description | Poids et environnement privés ; français qualifié sur CUDA                                                            |
| Fish Drama 3              | Dialogues, clonage et balises de jeu               | Poids officiels téléchargés ; connecteur local préparé, inférence non qualifiée sur la configuration de qualification |
| Stable Audio 3 Small SFX  | Bruitages depuis une description                   | Poids téléchargés après activation de l’accès ; génération CUDA qualifiée                                             |

## uCASTING

Dans le casting ou la bibliothèque, choisir **Chatterbox multilingue V3** ou **OmniVoice** dans la liste des moteurs de direction vocale. Le catalogue et les références sont communs aux moteurs. L’export conserve le moteur sélectionné dans `acting_model`. Les réglages d’émotion restent réservés au mode **Expressif · VoxCPM2** ; ils sont désactivés pour les moteurs dont cet adaptateur utilise le clonage fidèle. La consigne libre module aussi l’intensité de Chatterbox et les balises de jeu de Fish. Les balises Fish déjà présentes dans la réplique sont conservées.

Le sélecteur expose les 23 langues du catalogue amont. Qwen et VoxCPM2 restent limités aux dix langues Qwen dans cette version ; Chatterbox et OmniVoice permettent les autres. Le français a été testé acoustiquement. Les autres langues sont proposées selon les capacités annoncées des moteurs et restent à qualifier. Les extraits de la bibliothèque sont toujours créés avec Qwen ; une référence française peut servir au clonage vers une autre langue, avec un accent possible.

**Modèles et réglages → Installer / télécharger** télécharge les poids épinglés et installe le moteur isolé. **Bruitages** permet la génération, l’écoute et l’association d’un son au personnage actif ; le chemin est conservé dans `casting.json`. Le bouton SFX ne peut fonctionner avant que les fichiers et l’accès requis soient disponibles.

Installation en ligne de commande :

```bash
./linux/scripts/install-addon.sh chatterbox
./linux/scripts/install-addon.sh omnivoice
./linux/scripts/install-addon.sh sfx
```

Ces commandes installent les bibliothèques. Le téléchargement des poids s’effectue séparément depuis l’interface. Les environnements sont dans `.runtime/<moteur>-envs/<empreinte-du-verrou>` ; les anciens ne sont pas remplacés. Les verrous sont livrés dans le paquet. Chatterbox utilise la révision Git officielle qui expose V3, plutôt que le paquet PyPI qui expose encore V2, avec PyTorch 2.10.0+cu128 qualifié sur la RTX 5080 et setuptools 80.9.0 nécessaire à Perth. Le marquage audio Perth reste actif.

## ComfyUI

Nœuds installés sous `<dossier-ComfyUI>/custom_nodes/ucasting-local`, catégorie **uCASTING** :

- **Voix locale** : référence AUDIO + transcription + texte → AUDIO, choix Qwen, VoxCPM2, Chatterbox V3, OmniVoice ou serveur Fish local.
- **Créer une voix** : description + texte → AUDIO, avec Qwen VoiceDesign ou OmniVoice.
- **Transcrire un extrait** : AUDIO → texte et langue, avec Whisper.
- **Bruitage local** : description + durée + graine → AUDIO, avec Stable Audio SFX lorsque ses poids sont accessibles.

Les nœuds rendent les modèles d’images en cache à ComfyUI avant de lancer un processus privé, puis reçoivent un AUDIO standard `[batch, canaux, échantillons]`. Les générations locales uCASTING/du pont partagent un verrou de calcul. Le pont fonctionne hors ligne ; les téléchargements passent par une action explicite dans uCASTING. Aucun service cloud ni clé payante n’est utilisé. Le connecteur Fish ne permet que des adresses de boucle locale et refuse les redirections.

Redémarrer ComfyUI pour charger ces nœuds. Workflows d’exemple : `linux/comfy/ucasting-voice.json` et `ucasting-sfx.json`, également copiés dans le dossier du nœud. Charger le workflow vocal, choisir/téléverser son extrait dans **LoadAudio**, saisir sa transcription exacte puis lancer la file. Le workflow SFX nécessite l’accès et le téléchargement du modèle.

Les liens `<dossier-partagé>/<moteur>` pointent vers les snapshots de `.runtime/huggingface/hub`. Ce sont les mêmes fichiers que dans uCASTING, sans deuxième copie. La présence d’un dossier/lien ne signifie pas que son téléchargement est complet : l’application contrôle les fichiers requis.

Le fichier privé `~/.config/ucasting/comfy-bridge.json` indique le dossier applicatif et le runtime ; aucune clé n’y est stockée. Installation/reconfiguration du pont :

```bash
python3 linux/scripts/install-comfy-bridge.py --comfy "/chemin/vers/ComfyUI" --models "/chemin/vers/les-modeles-partages"
```

Le script installe uniquement ces nœuds, leurs workflows et les liens de modèles. Il conserve la version précédente de sa configuration et de son module lors d’un remplacement. Il ne modifie pas les autres nœuds, les workflows existants, `extra_model_paths.yaml` ni le venv ComfyUI. Pour désactiver le pont, déplacer seulement `custom_nodes/ucasting-local` hors de `custom_nodes`, puis redémarrer ComfyUI.

## Fish : poids prêts, capacité GPU insuffisante pour le déploiement officiel

Le connecteur appelle le serveur **SGLang-Omni** local, par défaut `http://127.0.0.1:8093/v1/audio/speech`. `UCASTING_FISH_URL` permet une autre adresse locale. Il transmet la référence comme données audio, pas comme URL externe. Les réponses sont converties en WAV PCM 16 bits.

Le déploiement officiel annonce 37 Go de poids FP8 ; la variante int4 demande encore 20,8 Go avant cache KV et vocodeur. Une carte disposant de 16 Go de VRAM ne peut pas contenir ces poids en entier. Le téléchargement ne suffit donc pas à permettre l’inférence locale avec ce déploiement. Aucun serveur lourd n’est démarré automatiquement et aucune réussite de synthèse Fish n’est revendiquée. Une implémentation avec déchargement CPU compatible ou un matériel disposant de davantage de VRAM reste nécessaire. Le connecteur accepte un serveur local fonctionnel lorsqu’il sera disponible.

Sources : [guide officiel Drama 3](https://sgl-project.github.io/sglang-omni/cookbook/fishaudio_drama3.html), [licence Fish](https://huggingface.co/fishaudio/drama-3/blob/main/LICENSE).

## Accès Stable Audio

Activer personnellement l’accès sur [la page officielle](https://huggingface.co/stabilityai/stable-audio-3-small-sfx), puis connecter Hugging Face localement avec `hf auth login` si nécessaire. Ne placer aucun jeton dans le projet ou dans une conversation. Le téléchargement reconnaît le fichier de connexion Hugging Face habituel, sans le copier dans le dépôt. Les conditions Stability Community et Gemma s’appliquent aux composants concernés.

## Qualification

Les tests utilisent une référence synthétique Qwen. Ils exécutent les callbacks Qt pour Chatterbox et OmniVoice, vérifient les WAV et leur reconnaissance par Whisper, puis le moteur conservé dans le casting. De vrais graphes ComfyUI ont généré et sauvegardé de l’audio avec Qwen, VoxCPM2, Chatterbox et OmniVoice. La transcription et les deux créateurs de voix sont également exercés. Les essais ComfyUI utilisent un serveur privé de qualification sur le port 8199, avec exclusivement le nœud uCASTING autorisé ; aucun autre nœud personnalisé n’est chargé. Ce serveur ne fait pas partie du lanceur habituel.

Les mises à jour Linux sont bloquées si les qualifications Chatterbox/OmniVoice échouent. La génération SFX sur CUDA fait aussi partie des contrôles obligatoires. Fish conserve un état distinct non qualifié sur ce GPU.
