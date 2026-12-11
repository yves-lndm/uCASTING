# Parité fonctionnelle avec mCASTING v2.9.0

Comparaison des sources officielles conservées dans `Sources/`, pas seulement des captures. État de uCASTING `2.9.0-linux.4`. Ce document décrit aussi les écarts : cette version n’est pas encore une copie fonctionnelle intégrale du Mac.

| Fonction Mac | Ubuntu | Qualification |
| --- | --- | --- |
| Projets, import JSON, fusion/id stables, casting et export projet | Disponible | Tests de contrats, unitaires et Qt |
| Imports CSV/TSV et texte `NOM : réplique` | Disponible | CSV avec séparateurs cités et texte multilignes testés |
| Langues principale/secondaire, préservation des dialogues, notes | Disponible pour les dix langues Qwen | Changement aller-retour FR/EN testé |
| 600 recettes, extraits, favoris, filtres et usage | Disponible | Catalogue comparé aux constantes Swift, filtres Qt |
| Génération de bibliothèque par lots avec pause/reprise | Disponible | Reprise des échantillons enregistrés, pause entre générations ; le lot complet de 600 voix n’a pas été exécuté |
| Voix clonées, écoute de l’extrait, transcription, remplacement, classement et suppression | Disponible | Audio français synthétique et tests de données ; suppression refusée tant que la voix est attribuée (plus conservateur que le Mac) |
| Liens audio/vidéo et glisser-déposer | Disponible via yt-dlp | Téléchargement HTTP d’un WAV et découpage réels ; YouTube et autres sites non testés |
| Base de répliques SQLite/FTS5 | Disponible | Recherche, filtres, export exhaustif JSON/CSV, remplacement transactionnel, suppression testés |
| Inbox `mcasting-inbox/1`, paquets répliques et voix | Disponible | Paquet audio synthétique, isolation des chemins et quarantaine testés ; échange avec mTALKIE lui-même non testé |
| Attribution originale/inspiration, provenance, lecture et génération dans la fiche, `assigned_lines` | Disponible | Inbox → MCP → attribution → Qwen CUDA → effet robot → export exécuté |
| Effets de créatures et animaux | 15 préréglages | Équivalents FFmpeg fournis par l’amont ; rendu audio robot testé. Réverbération/distorsion pas identiques aux unités Apple |
| Whisper | Disponible | Whisper officiel PyTorch plutôt que MLX, détection FR testée sur CUDA |
| Fidélité Qwen et jeu expressif | Disponible | Qwen officiel et VoxCPM2 ; Joyeux/Triste reconnus après génération CUDA. Intensité et timbre variables |
| Téléchargement, vérification et suppression des modèles privés | Disponible pour les moteurs portés | Révisions épinglées, poids et index contrôlés ; confirmation avant suppression |
| MCP | 22 outils | Les 20 outils de l’amont, plus transcription et traitement explicite de l’Inbox ; tests des contrats répliques |
| Icône officielle | Disponible | Copie exacte du PNG amont, MIT, mentions conservées |
| Mises à jour et retour arrière | Disponible | Qualification CUDA/Qt, signature Ed25519, activation atomique ; conservation de la version précédente |
| Comparaison de plusieurs moteurs et chronométrage | À porter | Deux modes disponibles, pas encore l’assistant de comparaison du Mac |
| Chatterbox multilingue V3 et ses langues supplémentaires | À porter/installer/qualifier | L’API officielle PyTorch doit être isolée ; aucune dépendance MLX ne peut être reprise telle quelle |
| OmniVoice | À porter/installer/qualifier | API officielle PyTorch à isoler et tester sur la RTX 5080 ; le codec embarqué possède sa propre licence Boson Higgs Audio 2 Community, distincte de celle du code OmniVoice |
| Fish Audio Drama 3 | À porter et qualifier | Modèle officiel 35B, licence Fish Audio Community ; aucun téléchargement ni acceptation de conditions n’a été effectué |
| Stable Audio 3 Small SFX (cris/bruitages génératifs) | Bloqué pour l’accès aux poids officiels, adaptateur non porté | Le dépôt HF officiel exige une connexion et l’acceptation personnelle du partage d’informations/conditions ; aucun miroir de contournement utilisé |
| Analyse de personnages par Ollama/LM Studio | À porter | Aucun serveur personnel ni contenu d’autres projets consulté |
| Serveur vocal réseau compatible OpenAI | À porter et tester avec un serveur choisi | Aucun serveur ni clé configurés automatiquement |
| ElevenLabs (catalogue, quota, coût et génération payante) | À porter et tester avec un compte | Aucune clé lue, aucun appel facturable effectué |
| Assistant de premiers pas / installation de skill chez les agents | À porter | MCP fonctionne par stdio ; aucune configuration d’un autre logiciel modifiée |
| Interface FR/EN/ES/IT, visites guidées, présence macOS | FR seulement ; visites à adapter | Les fonctions spécifiques à macOS ne sont pas exécutables sur Ubuntu |

## Sources des moteurs optionnels

- Chatterbox : <https://github.com/resemble-ai/chatterbox>.
- OmniVoice : <https://github.com/k2-fsa/OmniVoice>.
- Fish Drama 3 et licence : <https://huggingface.co/fishaudio/drama-3>, <https://huggingface.co/fishaudio/drama-3/blob/main/LICENSE>.
- Stable Audio SFX et accès conditionné : <https://huggingface.co/stabilityai/stable-audio-3-small-sfx>.

Ne pas déclarer une ligne « disponible/testée » avant son parcours réel. Les extensions peuvent être publiées séparément après leur propre qualification ; l’état des moteurs optionnels ne doit pas bloquer la livraison du correctif de défilement et de la base de répliques déjà utilisables.
