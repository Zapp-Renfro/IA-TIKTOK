# ==========================================
# config.py — Configuration centrale
# Tous les paramètres du pipeline en un seul endroit
# ==========================================

import os
import random

# ===== THÈME & STYLE =====
THEME           = None           # None = le LLM choisit librement le contexte
STYLE_HISTOIRE  = "dramatic"     # dramatic | mysterious | romantic | dark | inspirational
STYLE_IMAGE     = "cinematic illustration" # oil painting | cinematic | watercolor | anime | digital art
NB_PHRASES_MIN  = 4              # nombre minimum de phrases (vidéo ~35s)
NB_PHRASES_MAX  = 5              # nombre maximum de phrases (vidéo ~50s)
DUREE_MAX_VIDEO = 70             # durée cible en secondes — avertit si dépassée

# ===== PERSONNAGE =====
# None      = le LLM choisit aléatoirement parmi les catégories ci-dessous
# Exemples  : "Napoleon Bonaparte" | "Frida Kahlo" | "Nikola Tesla" | "Sherlock Holmes"
PERSONNAGE = None

# Catégories disponibles pour le choix aléatoire du LLM
# Commente les catégories que tu ne veux pas
CATEGORIES_PERSONNAGES = [
    "historical figures",       # Napoléon, Cléopâtre, Jules César, Alexandre le Grand...
    "scientists",               # Einstein, Tesla, Marie Curie, Darwin...
    "artists",                  # Van Gogh, Frida Kahlo, Da Vinci, Picasso...
    "philosophers",             # Socrate, Nietzsche, Simone de Beauvoir, Descartes...
    "explorers and conquerors", # Christophe Colomb, Magellan, Gengis Khan...
    "revolutionary leaders",    # Che Guevara, Gandhi, Jeanne d'Arc, Spartacus...
]

# ===== MOODS DISPONIBLES =====
# Ajoute ou retire des moods selon les dossiers que tu as dans music/
MOODS_DISPONIBLES = [
    "sad",
    "epic",
    "romantic",
    "mysterious",
    # "dark",
    # "hopeful",
    # "angry",
    # "peaceful",
]

# ===== MODÈLES =====
MODELE_LLM           = "llama3"
LLM_MAX_RETRIES      = 5              # relances si le JSON est invalide
LLM_TIMEOUT          = 120            # secondes avant abandon d'un appel Ollama (None = sans limite)
MODELE_SDXL          = "RunDiffusion/Juggernaut-XL-v9"
IP_ADAPTER_REPO      = "h94/IP-Adapter"
IP_ADAPTER_SUBFOLDER = "sdxl_models"
IP_ADAPTER_WEIGHTS   = "ip-adapter_sdxl.bin"

# ===== VOIX =====
# "kokoro-onnx" → Kokoro ONNX (local, haute qualité, recommandé)
#                 pip install kokoro-onnx
#                 Les modèles sont téléchargés automatiquement au premier lancement (~300 MB)
# "edge"        → Edge TTS (gratuit, local, qualité basique) — fonctionne sans install
# "kokoro"      → Kokoro complet (bloqué sur Windows si politique sécurité stricte)
# "elevenlabs"  → ElevenLabs (payant, meilleure qualité)
MODE_VOIX           = "kokoro-onnx"   # ← passer à "kokoro-onnx" après : pip install kokoro-onnx

# Kokoro TTS — voix disponibles :
#   Anglais américain : am_adam | am_michael | af_heart | af_bella
#   Anglais britannique : bm_george | bm_lewis | bf_emma | bf_isabella
#   bf_emma = voix féminine britannique, douce et narrative
KOKORO_VOICE        = "bf_emma"
KOKORO_SPEED        = 0.85           # 0.8=lent dramatique | 1.0=normal | 1.1=vif

ELEVENLABS_API_KEY  = "VOTRE_CLE_ICI"
ELEVENLABS_VOICE_ID = "pNInz6obpgDQGcFmaJgB"   # Adam
EDGE_VOICE          = "en-US-ChristopherNeural"
LANGUE              = "english"

# ===== IMAGE =====
WIDTH              = 768         # résolution native SDXL pour 9:16 (sweet spot ~1MP)
HEIGHT             = 1344        # upscalé à 1080×1920 après génération (distorsion <2%)
WIDTH_FINAL        = 1080        # résolution finale de la vidéo
HEIGHT_FINAL       = 1920
INFERENCE_STEPS    = 40          # 20 = rapide | 30 = équilibre | 40 = qualité max
GUIDANCE_SCALE     = 7.0         # 4.0 = créatif | 7.0 = équilibre | 9.0 = strict
IP_ADAPTER_SCALE   = 0.6         # 0.4 = libre | 0.6 = équilibre | 0.8 = très stable
UPSCALE_METHOD     = "realesrgan"  # "lanczos" | "realesrgan" (pip install basicsr realesrgan)
AVEC_REFINER       = False         # 2e passe SDXL Refiner — désactivé (sature la VRAM avec Base+IP-Adapter)

# ===== TEXT-TO-VIDEO (expérimental) =====
# pip install diffusers imageio imageio-ffmpeg  (diffusers est déjà installé pour SDXL)
# Basculer VIDEO_GENERATION_MODE = "text2video" pour utiliser CogVideoX à la place de SDXL
VIDEO_GENERATION_MODE = "image"      # "image" (SDXL, défaut) | "text2video" (CogVideoX-5b)
T2V_MODEL             = "THUDM/CogVideoX-5b"
T2V_NUM_FRAMES        = 49           # 49 frames à 8fps ≈ 6.1s par clip
T2V_STEPS             = 50           # 30 = rapide | 50 = qualité max
T2V_GUIDANCE_SCALE    = 6.0
T2V_FPS_GENERATION    = 8            # FPS interne du modèle (différent de FPS final = 30)

# ===== SOUS-TITRES =====
SOUS_TITRES = {
    "taille_police"      : 68,           # taille de base
    "couleur_texte"      : "white",
    "couleur_contour"    : "black",
    "epaisseur_contour"  : 3,            # contour fin style moderne
    "position_y"         : 0.73,         # 0.0 = haut | 1.0 = bas
    "max_mots_par_ligne" : 4,            # 4 mots par ligne — plus naturel avec police réduite
    "police"             : r"C:\Windows\Fonts\impact.ttf",   # Impact — style TikTok viral
    "scale_actif"        : 1.2,          # le mot en cours est 20% plus grand
    "fond_alpha"         : 130,          # fond sombre derrière le texte (0=off, 255=opaque)
    "majuscules"         : True,         # UPPERCASE style TikTok viral
    "couleur_fond_actif" : (255, 220, 0),  # jaune vif derrière le mot actif
    "fond_actif_alpha"   : 210,            # opacité boîte mot actif (0=off, 255=opaque)
}

# ===== VIDÉO =====
FPS      = 30
ZOOM_MAX = 1.08     # zoom de travail pour les effets Ken Burns
CODEC    = "libx264"

# Transition entre segments (fondu enchaîné)
TRANSITION_DUREE = 0.3   # secondes | 0 = désactivé

# Séquence Ken Burns — cycle automatique sur les images
# zoom_in | zoom_out | pan_right | pan_left
KEN_BURNS_SEQUENCE = ["zoom_in", "zoom_out"]

# ===== AUDIO =====
VOLUME_VOIX    = 1.0
VOLUME_MUSIQUE = 0.15    # 0.0 = muet | 1.0 = volume max
AVEC_MUSIQUE   = True

# ===== FORMAT QUIZ =====
QUIZ_NB_ARMURES   = 6
QUIZ_TITLE_DUREE  = 3.5              # secondes pour le title card
QUIZ_ITEM_DUREE   = 4.0              # secondes par item (pas de voix — durée fixe)
QUIZ_STYLE_IMAGE  = "oil painting"   # style artistique des armures
QUIZ_LANGUE       = "french"         # langue du contenu (french | english)
QUIZ_MOOD         = "epic"           # mood par défaut si le LLM échoue
QUIZ_FOND_COULEUR = (12, 8, 20)      # couleur de fond title card (violet très sombre)

# Titre affiché sur les images items
# Police médiévale recommandée : télécharger "MedievalSharp.ttf" ou "Cinzel-Regular.ttf"
# depuis Google Fonts, placer dans fonts/ à la racine du projet
QUIZ_TITRE_POLICE = "fonts/MedievalSharp.ttf"   # fallback automatique sur Arial si absent
QUIZ_TITRE_TAILLE = 72                           # taille de la police

# ===== PUBLICATION TIKTOK =====
# Kill switch global — False = pipeline tourne normalement sans rien publier
TIKTOK_ENABLED = True

# Chemin vers le fichier cookies exporté depuis le navigateur (format Netscape)
# Obtenir les cookies : installer l'extension "Get cookies.txt LOCALLY" sur Chrome/Firefox,
# se connecter à TikTok, exporter → placer le fichier ici
TIKTOK_COOKIES_PATH = "cookies.txt"

# Suffixe ajouté automatiquement à la fin de chaque description
TIKTOK_DESCRIPTION_SUFFIX = " #fyp #ia #shorts"

# Intervalle entre deux publications automatiques (scheduler.py)
TIKTOK_SCHEDULE_INTERVAL_HOURS = 1

# ===== CHEMINS =====
FFMPEG_PATH = r"C:\ffmpeg\bin\ffmpeg.exe"

DOSSIERS = {
    "images"  : "output/images",
    "voix"    : "output/voix",
    "video"   : "output/video",
    "musique" : "output/musique",
}

MUSIC_ROOT = "music"   # structure : music/sad/ | music/epic/ | music/romantic/ | ...

# ===== CRÉATION DES DOSSIERS =====
def init_dossiers():
    for dossier in DOSSIERS.values():
        os.makedirs(dossier, exist_ok=True)
    for mood in MOODS_DISPONIBLES:
        os.makedirs(os.path.join(MUSIC_ROOT, mood), exist_ok=True)
    print("📁 Dossiers initialisés")