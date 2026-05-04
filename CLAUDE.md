# IA-TIKTOK — Plan de développement

Pipeline de génération automatique de vidéos TikTok verticales (1080×1920).
Histoires narratives en anglais avec voix, images IA et sous-titres animés.

---

## Instructions pour Claude

### Règles de travail
- Toujours lire un fichier avant de le modifier
- Ne jamais modifier `config.py` sans signaler l'impact sur les autres modules
- Après chaque modification d'un module, indiquer la commande de test isolé correspondante
- Les imports dans `voice.py` sont lazy (dans la fonction) — ne pas les remonter au niveau module
- Ne jamais hardcoder de chemins — tout passe par `config.py` et `DOSSIERS`
- Le fichier audio de sortie peut être `.wav` (kokoro-onnx) ou `.mp3` (edge/elevenlabs) — toujours utiliser le chemin retourné par `generate_voice()`

### Ce qu'il ne faut pas toucher sans discussion
- La logique IP-Adapter dans `modules/image.py` — fragile, l'ancre (image 0) conditionne les 3 suivantes
- Le rendu frame-par-frame dans `modules/subtitle.py` — intentionnel pour le contrôle pixel précis
- L'ordre des étapes dans `pipeline.py` — voix avant images (la durée audio détermine le timing vidéo)

### Conventions de code
- Langue : commentaires et docstrings en français, code (variables, fonctions) en anglais
- Prints de progression : utiliser les emojis existants (✅ ❌ ⚠️ 📖 🎙️ 🎨 🎬 🎵)
- Pas de classes — modules fonctionnels uniquement
- Config centrale : tout paramètre ajusté par l'utilisateur va dans `config.py`

### Sécurité
- `ELEVENLABS_API_KEY` dans `config.py` ne doit jamais être commité — vérifier `.gitignore`
- `TIKTOK_ACCESS_TOKEN` et credentials OAuth idem
- Ne jamais logger les clés API dans les prints

---

## Prérequis système

### Versions
- Python : 3.10 – 3.12 (kokoro-onnx ne supporte pas 3.13+)
- CUDA : 11.8 ou 12.x (pour SDXL sur GPU)
- ffmpeg : installé dans `C:\ffmpeg\bin\` (chemin dans `config.py → FFMPEG_PATH`)

### GPU
- SDXL nécessite un GPU avec **≥8 GB VRAM** (float16)
- Le pipeline peut tourner en CPU-only mais la génération d'images prendra 10-20x plus longtemps
- Kokoro ONNX et MoviePy tournent sur CPU — seul SDXL utilise le GPU

### Installation from scratch
```bash
# 1. Créer l'environnement virtuel
python -m venv .venv
.venv\Scripts\activate

# 2. Dépendances principales
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
pip install diffusers transformers accelerate
pip install moviepy pillow numpy
pip install edge-tts nest_asyncio
pip install kokoro-onnx soundfile
pip install elevenlabs   # optionnel

# 3. Ollama (LLM local)
# Télécharger depuis https://ollama.com
ollama pull llama3

# 4. ffmpeg
# Télécharger depuis https://ffmpeg.org/download.html
# Extraire dans C:\ffmpeg\
```

### Gotchas Windows
- `kokoro` (version complète) est bloqué par Windows AppLocker/WDAC via la DLL thinc → utiliser `kokoro-onnx` à la place
- Si ffmpeg n'est pas trouvé : vérifier `FFMPEG_PATH` dans `config.py`
- Chemins Windows : toujours utiliser des raw strings `r"C:\..."` dans `config.py`

---

## Stack technique

| Composant | Technologie | Mode |
|---|---|---|
| LLM (narratif) | Ollama + llama3 | local |
| Images | SDXL base + IP-Adapter | local GPU |
| Voix | Kokoro ONNX (`bm_george`) | local CPU |
| Sous-titres | PIL (rendu frame par frame) | local CPU |
| Montage | MoviePy + ffmpeg | local CPU |
| Musique | MP3 locaux triés par mood | local |

---

## Architecture

```
config.py          ← tous les paramètres (une seule source de vérité)
pipeline.py        ← orchestrateur principal
modules/
  story.py         ← Ollama → JSON (personnage, histoire, prompts, mood)
  image.py         ← SDXL + IP-Adapter → 4 images 1080×1920
  voice.py         ← TTS → .wav (kokoro-onnx) ou .mp3 (edge/elevenlabs)
  subtitle.py      ← PIL → rendu karaoke + Ken Burns par frame
  music.py         ← sélection MP3 par mood + fusion ffmpeg
  video.py         ← assemblage segments + transitions crossfade
models/
  kokoro/          ← kokoro-v1.0.onnx + voices-v1.0.bin (auto-téléchargés ~340 MB)
  ip_adapter/      ← ip-adapter_sdxl.bin
music/
  sad/ epic/ romantic/ mysterious/   ← MP3 par mood (à fournir manuellement)
output/
  images/          ← image_0.png … image_3.png (écrasés à chaque run)
  voix/            ← voix_finale.wav ou .mp3 (écrasé à chaque run)
  video/           ← tiktok_final.mp4 (écrasé à chaque run) + temp_mute.mp4 (supprimé)
```

> ⚠️ Les fichiers output sont écrasés à chaque run. Sauvegarder manuellement les vidéos à conserver.
> À corriger en Phase 4 : nommage horodaté.

---

## État actuel — Ce qui est fait ✅

- [x] Pipeline complet fonctionnel (story → voice → images → video)
- [x] Sous-titres style TikTok viral (MAJUSCULES, mot actif scalé 120%, contour 6px, fond semi-transparent)
- [x] Ken Burns varié par segment (zoom_in / zoom_out / pan_right / pan_left)
- [x] Transitions crossfade 0.3s entre segments
- [x] Voix Kokoro ONNX locale (bm_george — voix grave britannique)
- [x] Cache image PIL (évite relecture disque à chaque frame)
- [x] Langue anglaise (LLM + TTS)
- [x] IP-Adapter pour cohérence visuelle entre les 4 images
- [x] Sélection musicale par mood (sad / epic / romantic / mysterious)

---

## Plan de développement — Prochaines étapes

### PHASE 1 — Qualité visuelle (priorité haute)

#### 1.1 Upscale Real-ESRGAN
- **Objectif** : remplacer l'upscale Lanczos (608→1080) par Real-ESRGAN
- **Fichier** : `modules/image.py` — fonction `generate_image()`
- **Package** : `pip install basicsr realesrgan`
- **Impact** : textures nettes, pas de flou sur les visages
- **Config** : ajouter `UPSCALE_METHOD = "realesrgan"  # lanczos | realesrgan`

#### 1.2 SDXL Refiner (2e passe)
- **Objectif** : passer l'image générée par le refiner SDXL pour plus de détail
- **Fichier** : `modules/image.py`
- **Modèle** : `stabilityai/stable-diffusion-xl-refiner-1.0`
- **Config** : ajouter `AVEC_REFINER = False  # True = +qualité, +temps`
- **Note** : nécessite ~12 GB VRAM total, désactivé par défaut

#### 1.3 Cohérence des visages (IP-Adapter FaceID)
- **Objectif** : même visage du personnage sur les 4 images
- **Fichier** : `modules/image.py`
- **Package** : variante FaceID de IP-Adapter
- **Note** : nécessite une image de référence du personnage

---

### PHASE 2 — Qualité narrative (priorité moyenne)

#### 2.1 Modèle LLM plus puissant
- **Objectif** : histoires plus riches et moins génériques
- **Fichier** : `config.py` → `MODELE_LLM`
- **Options** :
  - `llama3.1:70b` — meilleur, plus lent (`ollama pull llama3.1:70b`)
  - `mistral-nemo` — bon équilibre vitesse/qualité
  - `gemma3:27b` — très bon pour le narratif

#### 2.2 Retry automatique si JSON invalide
- **Objectif** : relancer le LLM max 3 fois si la réponse JSON est malformée
- **Fichier** : `modules/story.py` — fonction `get_story_data()`
- **Config** : ajouter `LLM_MAX_RETRIES = 3`
- **Code** : wrapper `for attempt in range(LLM_MAX_RETRIES)`

#### 2.3 Historique des personnages générés
- **Objectif** : éviter de répéter le même personnage sur plusieurs vidéos
- **Fichier** : nouveau `modules/history.py`
- **Stockage** : `output/history.json` — liste des personnages déjà utilisés
- **Intégration** : passer la liste au prompt LLM (`"Avoid these characters: ..."`)

---

### PHASE 3 — Publication TikTok (priorité haute)

#### 3.1 Titre, hashtags et description (à faire en premier)
- **Objectif** : enrichir le JSON du LLM avec les métadonnées TikTok
- **Fichier** : `modules/story.py` — ajouter dans le prompt et la normalisation
- **Champs à ajouter dans le JSON LLM** :
  - `titre` : accroche courte (<100 caractères)
  - `hashtags` : liste de 5-8 hashtags pertinents (`#history #storytime ...`)
  - `description` : texte de la caption TikTok (<150 caractères)
- **Utilité immédiate** : même sans publication auto, prêt à copier-coller

#### 3.2 Module publish.py
- **Fichier** : `modules/publish.py`
- **Interface** :
```python
def publier_tiktok(video_path, titre, description, hashtags, scheduled_time=None):
    # Choisit le backend selon config TIKTOK_MODE
    pass
```
- **Config** : ajouter `TIKTOK_MODE = "api"  # api | tierce | desactive`

#### 3.3 Option A — TikTok Content Posting API (officielle)
- Créer un compte sur https://developers.tiktok.com
- Créer une app → obtenir `client_key` + `client_secret`
- Flow OAuth 2.0 → access token
- Endpoint : `POST https://open.tiktokapis.com/v2/post/publish/video/init/`
- **Config** : ajouter `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_ACCESS_TOKEN`
- **Délai** : approbation manuelle de l'app (~1 semaine)

#### 3.4 Option B — API tierce (plus rapide à démarrer)
- Services : Publer, Later, Metricool (tous ont une API REST)
- Envoi vidéo + caption via leur API → ils publient sur TikTok
- Pas besoin d'app TikTok Developer
- **Coût** : ~$15-20/mois

---

### PHASE 4 — Automatisation et robustesse (priorité basse)

#### 4.1 Nommage horodaté des sorties
- **Objectif** : ne plus écraser `tiktok_final.mp4` à chaque run
- **Fichier** : `modules/video.py` et `pipeline.py`
- **Format** : `tiktok_YYYYMMDD_HHMMSS_<personnage>.mp4`
- **Simple** : `datetime.now().strftime("%Y%m%d_%H%M%S")`

#### 4.2 Mode batch — générer N vidéos d'affilée
- **Fichier** : `batch.py` (nouveau, à la racine)
- **Usage** : `python batch.py --count 5`
- **Logique** : boucle sur `creer_tiktok()`, pause de 30s entre chaque run

#### 4.3 Scheduler — publication programmée
- **Objectif** : générer + publier automatiquement à heure fixe
- **Outil** : `schedule` (pip) ou Windows Task Scheduler
- **Fichier** : `scheduler.py`
- **Config** : ajouter `HEURE_PUBLICATION = "18:00"`, `FREQUENCE = "daily"`

#### 4.4 Dashboard simple (optionnel)
- **Stack** : Streamlit (`pip install streamlit`)
- **Fichier** : `dashboard.py`
- **Usage** : `streamlit run dashboard.py`
- **Contenu** : liste des vidéos générées, statut publication, aperçu

---

## Ordre d'implémentation recommandé

```
1. [4.1] Nommage horodaté                            ← 10 lignes, évite les pertes
2. [3.1] Titre + hashtags dans le LLM                ← facile, utile immédiatement
3. [2.2] Retry JSON automatique                      ← robustesse, ~20 lignes
4. [2.3] Historique personnages                      ← évite répétitions
5. [1.1] Real-ESRGAN upscale                         ← gain visuel majeur
6. [3.2] Module publish.py + option choisie          ← objectif principal
7. [4.2] Mode batch                                  ← productivité
8. [1.2] SDXL Refiner                                ← si VRAM ≥12 GB
9. [4.3] Scheduler                                   ← automatisation totale
```

---

## Commandes utiles

```bash
# Pipeline complet
python pipeline.py

# Tests isolés par module
python modules/story.py      # génération d'histoire (Ollama requis)
python modules/voice.py      # synthèse vocale → output/voix/voix_test.wav
python modules/image.py      # génération d'images (GPU requis)
python modules/subtitle.py   # sous-titres → nécessite output/images/image_0.png
python modules/video.py      # assemblage → nécessite images + voix_test.wav ou .mp3
python modules/music.py      # liste les musiques disponibles par mood

# Prérequis avant pipeline
ollama serve                 # démarrer le LLM en arrière-plan
```

---

## Fichiers à ne pas commiter (.gitignore)

```
# Modèles lourds
models/
.venv/

# Outputs
output/

# Clés API
# (config.py contient ELEVENLABS_API_KEY et futurs tokens TikTok)
# → Utiliser config.local.py ou variables d'environnement en production

# Musiques (droits d'auteur)
music/
```

---

## Notes importantes

- **VRAM** : SDXL nécessite ~8 GB. Avec le Refiner : ~12 GB.
- **Temps de génération** : ~3-5 min par vidéo (images = étape la plus longue)
- **Kokoro ONNX** : modèles téléchargés une seule fois dans `models/kokoro/` (~340 MB)
- **IP-Adapter** : l'image 0 est l'ancre visuelle — si elle est mauvaise, les 3 suivantes le seront aussi. Relancer suffit.
- **ffmpeg** : doit être installé et le chemin renseigné dans `config.py → FFMPEG_PATH`
- **Ollama** : doit tourner en arrière-plan (`ollama serve`) avant de lancer le pipeline
- **Audio** : la voix est générée en `.wav` (kokoro-onnx) ou `.mp3` (edge/elevenlabs) — ffmpeg gère les deux
