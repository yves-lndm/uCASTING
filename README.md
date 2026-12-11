# uCASTING

Casting vocal local pour Ubuntu, dérivé de [mCASTING](https://github.com/starbudweiser/mCASTING). Interface Qt native, bibliothèque de voix, génération Qwen3-TTS sur CUDA, clonage vocal expressif VoxCPM2, transcription automatique Whisper, base de répliques avec Inbox et serveur MCP.

**Portage Ubuntu : Yves, avec ChatGPT (OpenAI) — GPT-6, via Codex.**
**Co-auteur du portage Ubuntu : ChatGPT (OpenAI) — GPT-6, via Codex.**
Projet amont : Starbudweiser & Claude Code (Anthropic), licence MIT. Les mentions d’origine sont conservées.

## Installation et utilisation

La parité avec le Mac est suivie dans [PARITY.md](linux/PARITY.md), avec les fonctions disponibles et celles restant à porter.

Voir [la documentation Ubuntu](linux/README.md) pour l’installation, les fonctionnalités portées, les tests et les mises à jour signées.

```bash
./linux/scripts/install-engine.sh
./linux/scripts/install-ui.sh
./linux/scripts/install-emotion.sh
./linux/ucasting-launch
```

Les formats `mcasting/1` et `mcasting-project/1` restent compatibles avec mCASTING. Les données, les modèles et les environnements privés ne sont pas inclus dans les publications.
