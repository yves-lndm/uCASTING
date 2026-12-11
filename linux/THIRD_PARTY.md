# Licences et redistribution

Audit du 11 décembre 2026, tag amont v2.8.0, commit b4c447818e2d9375b2605932320c3e92ae22a58d.

- Code, recettes, textes d’échantillon et icône du dépôt mCASTING : licence MIT, copyright (c) 2026 Starbudweiser. LICENSE est conservé dans chaque archive Linux. La traduction des modèles de données, du catalogue, de l’import/export et des outils MCP reprend ces sources avec attribution dans les modules Python.
- Aucun poids de modèle, échantillon de voix d’acteur, paquet de répliques ou média de démonstration amont n’est inclus dans le paquet Linux. Les vidéos et captures du dépôt sont conservées dans l’historique amont ; elles ne sont pas redistribuées dans les builds Linux.
- Qwen3-TTS officiel : API qwen-tts 0.1.1, Apache-2.0. Modèles officiels sélectionnés : VoiceDesign 1.7B et Base 0.6B, Apache-2.0 selon leurs cartes Hugging Face vérifiées ; dépôts et révisions exactes dans models.json. Le tokenizer est inclus dans chacun des snapshots de modèle. L’entrée tokenizer de models.json documente sa provenance séparée, sans téléchargement séparé. Les copies locales téléchargées conservent leurs cartes README indiquant la licence. Les modèles MLX amont ne sont pas employés.
- Les bibliothèques Python sont téléchargées lors de l’installation dans un venv privé et ne sont pas incorporées à l’archive applicative. requirements.lock consigne les versions exactes ; leurs métadonnées et licences restent dans les distributions installées. PyTorch et torchaudio 2.10.0+cu128 fournissent les bibliothèques CUDA privées nécessaires. Aucune modification du CUDA système ni de ComfyUI.
- FFmpeg/ffplay et Tk sont des dépendances du système Ubuntu, non redistribuées dans l’archive.
- Les modèles optionnels Fish Audio Drama, Stable Audio SFX, Chatterbox, OmniVoice et Whisper du catalogue macOS ne sont pas téléchargés ni redistribués. Les conditions Fish Audio Community et Stability AI Community ne sont donc pas supposées couvertes par MIT.
- Les références vocales et répliques importées restent des données utilisateur. La licence du logiciel et du modèle n’accorde aucun droit sur une voix d’acteur ou un enregistrement tiers. Le formulaire de clonage demande de confirmer les droits. Les essais de portage utilisent uniquement une référence créée par VoiceDesign pour ces essais.

Sources :
- https://github.com/starbudweiser/mCASTING/blob/v2.8.0/LICENSE
- https://github.com/QwenLM/Qwen3-TTS/blob/main/LICENSE
- https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign
- https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base
- https://huggingface.co/Qwen/Qwen3-TTS-Tokenizer-12Hz

Avant toute future redistribution de poids, de voix ou de ressources supplémentaires, compléter cet audit et inclure leurs mentions et licences propres. Le workflow actuel distribue seulement le code Linux et l’icône sous MIT.

- Interface native Qt/PySide6 6.12.1 : distributions Qt for Python sous LGPLv3/GPLv3 ou licence commerciale selon les composants. Les widgets utilisés sont chargés dynamiquement depuis le venv privé ; les roues et les bibliothèques Qt ne sont pas redistribuées dans l’archive applicative. Leurs fichiers de licence sont conservés dans le venv. Versions verrouillées dans ui-requirements.lock. Source : https://doc.qt.io/qtforpython-6/licenses.html

- Icône active `assets/ucasting.png` : copie exacte de `assets/icon-1024.png` du tag amont v2.9.0, sous MIT, copyright 2026 Starbudweiser. Le dessin est construit dans `assets/make_icon.swift` (formes géométriques Cocoa : micro blanc, fond orange, trois points), sans SF Symbols ni ressource Apple incorporée. Cocoa sert uniquement à dessiner le PNG ; il ne rend pas le dessin spécifique à une licence macOS. LICENSE est inclus dans chaque archive. Le SVG uCASTING antérieur reste une ressource du portage, inutilisée par le lanceur.

- Transcription : `openai/whisper-large-v3-turbo`, licence MIT, révision épinglée dans models.json. API Transformers déjà installée dans le moteur privé ; aucun service distant de transcription.
- Clonage expressif : VoxCPM 2.0.3 et modèle `openbmb/VoxCPM2`, licence Apache-2.0, révision épinglée. Dépendances dans emotion-requirements.lock, venv distinct et versionné. Normalisation externe et débruitage désactivés pour éviter tout modèle auxiliaire non audité. Les poids ne sont pas inclus dans les archives.
Sources : https://huggingface.co/openai/whisper-large-v3-turbo ; https://huggingface.co/openbmb/VoxCPM2 ; https://github.com/OpenBMB/VoxCPM/blob/main/LICENSE

- Base de répliques, Inbox, import de dialogues et effets : adaptation Python de LinesStore.swift, InboxImporter.swift, DialogueAnalyzer.swift et CreatureFX.swift du tag v2.9.0, sous MIT (Starbudweiser). SQLite/FTS5 provient de la bibliothèque standard de l’hôte. Les effets utilisent les équivalents FFmpeg explicitement exportés par l’amont, sans redistribuer AVFoundation. yt-dlp et FFmpeg restent des programmes Ubuntu externes ; aucun binaire tiers supplémentaire n’est livré.

- Chatterbox : code officiel MIT (révision Git épinglée dans chatterbox-requirements.lock), poids ResembleAI/chatterbox révision épinglée dans models.json ; V3 utilisé. Perth et ses modèles de marquage restent actifs. L’auxiliaire de segmentation chinoise spacy-pkuseg est préparé depuis sa release officielle v0.0.26, archive épinglée par SHA-256, dans le HOME privé du moteur. Aucun de ces poids n’est redistribué.
- OmniVoice : code Apache-2.0, package 0.2.1 ; les poids embarquent un codec sous Boson Higgs Audio 2 Community License (fichier audio_tokenizer/LICENSE conservé dans le snapshot). Ne pas assimiler la licence du codec à celle du code.
- Fish Drama 3 : Fish Audio Community License ; poids privés téléchargés, sans redistribution. Le connecteur n’est pas une offre de service hébergé et son inférence sur une configuration à 16 Go de VRAM n’est pas qualifiée.
- Stable Audio 3 : code MIT, révision Git épinglée dans sfx-requirements.lock ; poids Stability Community et composants Gemma, accès personnel conditionné via HF. L’archive applicative ne contient ni poids, ni jeton, ni acceptation de licence au nom de l’utilisateur.
- Les nœuds ComfyUI sont du code du portage uCASTING. Ils ne copient aucun code provenant d’autres nœuds installés ; ComfyUI lui-même n’est pas redistribué.
