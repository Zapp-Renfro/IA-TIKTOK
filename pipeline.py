# ==========================================
# pipeline.py — Orchestrateur principal
# Lance la génération complète d'une vidéo TikTok
# ==========================================

import os
import re
import time
import traceback
from datetime import datetime
from config import (
    THEME, STYLE_HISTOIRE, STYLE_IMAGE,
    NB_PHRASES_MIN, NB_PHRASES_MAX, DUREE_MAX_VIDEO,
    DOSSIERS, init_dossiers, UPSCALE_METHOD, VIDEO_GENERATION_MODE, TIKTOK_ENABLED
)
from modules.story             import get_story_data, afficher_story_data
from modules.voice             import generate_voice_segmente
from modules.music             import lister_musiques
from modules.tiktok_publisher  import publish_to_tiktok
from modules.subtitle          import vider_cache as vider_cache_images


def verifier_dependances():
    """Vérifie les dépendances optionnelles et avertit si manquantes."""
    avertissements = []

    if UPSCALE_METHOD == "realesrgan":
        try:
            import realesrgan  # noqa: F401
        except ImportError:
            avertissements.append("⚠️ realesrgan manquant → pip install basicsr realesrgan (fallback sur lanczos)")

    if VIDEO_GENERATION_MODE == "text2video":
        try:
            import imageio  # noqa: F401
        except ImportError:
            avertissements.append("⚠️ imageio manquant → pip install imageio imageio-ffmpeg (requis pour text2video)")

    if TIKTOK_ENABLED:
        try:
            import playwright  # noqa: F401
        except ImportError:
            avertissements.append("⚠️ playwright manquant → pip install playwright && playwright install chromium (requis pour publication TikTok)")

    try:
        import stable_whisper  # noqa: F401
    except ImportError:
        avertissements.append("⚠️ stable-ts manquant → pip install stable-ts (sync karaoke mot par mot désactivée)")

    if avertissements:
        print("─────────────────────────────────────")
        for msg in avertissements:
            print(msg)
        print("─────────────────────────────────────")


def creer_tiktok(
    theme          = THEME,
    style_histoire = STYLE_HISTOIRE,
    style_image    = STYLE_IMAGE,
    nb_phrases_min = NB_PHRASES_MIN,
    nb_phrases_max = NB_PHRASES_MAX,
):
    """
    Pipeline complet de génération d'une vidéo TikTok.

    Étapes :
        1. Génération histoire + mood         (Ollama / llama3)
        2. Génération voix phrase par phrase  (Kokoro ONNX)
        3. Génération images cohérentes       (SDXL + IP-Adapter)
        4. Assemblage vidéo + sous-titres     (MoviePy + PIL)
        5. Fusion audio + musique             (ffmpeg)

    Args:
        theme          : sujet de la vidéo
        style_histoire : ton narratif
        style_image    : style artistique des images
        nb_phrases_min : nombre minimum de phrases
        nb_phrases_max : nombre maximum de phrases (cible ~70s)

    Returns:
        str : chemin vers la vidéo finale
        None: en cas d'erreur
    """

    debut = time.time()

    print("╔══════════════════════════════════════╗")
    print("║        IA-TIKTOK  —  PIPELINE        ║")
    print("╚══════════════════════════════════════╝")
    print(f"  Thème   : {theme}")
    print(f"  Style   : {style_histoire} / {style_image}")
    print(f"  Phrases : {nb_phrases_min} à {nb_phrases_max}  (cible ≤ {DUREE_MAX_VIDEO}s)")
    print("─────────────────────────────────────")

    # ── Init dossiers + vérification dépendances ──────────────────────────
    init_dossiers()
    verifier_dependances()

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 1 — HISTOIRE
    # ══════════════════════════════════════════════════════════════════════
    print("\n📖 ÉTAPE 1 — Génération de l'histoire...")

    data = get_story_data(theme, style=style_histoire,
                          nb_phrases_min=nb_phrases_min, nb_phrases_max=nb_phrases_max)
    if not data:
        print("❌ Échec de la génération de l'histoire. Abandon.")
        return None

    histoire       = data["histoire"]
    image_prompts  = data["image_prompts"]
    image_types    = data.get("image_types", [])
    mood           = data["mood"]
    personnage     = data.get("personnage", "unknown")
    titre          = data.get("titre", "")
    hashtags       = data.get("hashtags", [])
    description    = data.get("description", "")

    slug   = re.sub(r"[^a-z0-9]+", "_", personnage.lower()).strip("_")[:20]
    run_id = datetime.now().strftime("%Y%m%d_%H%M") + "_" + slug

    afficher_story_data(data)

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 2 — VOIX (une phrase à la fois pour sync exacte)
    # ══════════════════════════════════════════════════════════════════════
    print("\n🎙️ ÉTAPE 2 — Génération de la voix...")
    try:
        chemin_voix, durees_phrases, timestamps_par_phrase = generate_voice_segmente(histoire, nom_base=run_id)
    except Exception as e:
        print(f"❌ ÉTAPE 2 — Erreur voix : {e}")
        traceback.print_exc()
        return None
    duree_voix = sum(durees_phrases)
    if duree_voix > DUREE_MAX_VIDEO:
        print(f"⚠️ Durée voix : {round(duree_voix, 1)}s > {DUREE_MAX_VIDEO}s (cible dépassée)")

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 3 — IMAGES ou CLIPS TEXT-TO-VIDEO
    # ══════════════════════════════════════════════════════════════════════

    try:
        if VIDEO_GENERATION_MODE == "text2video":
            print("\n🎥 ÉTAPE 3 — Génération des clips text-to-video (CogVideoX)...")
            from modules.clip  import charger_modele_t2v, generer_sequence_clips
            from modules.video import assembler_video_clips
            charger_modele_t2v()
            chemins_clips = generer_sequence_clips(image_prompts, style=style_image)

            print("\n🎬 ÉTAPE 4 — Assemblage vidéo + audio (mode text-to-video)...")
            video_finale = assembler_video_clips(
                chemins_clips=chemins_clips,
                histoire=histoire,
                chemin_voix=chemin_voix,
                mood=mood,
                durees_phrases=durees_phrases,
                nom_base=run_id,
                timestamps_par_phrase=timestamps_par_phrase,
            )

        else:
            print("\n🎨 ÉTAPE 3 — Génération des images (SDXL)...")
            from modules.image import charger_modele, generer_sequence_images
            from modules.video import assembler_video
            charger_modele()
            chemins_images = generer_sequence_images(image_prompts, style=style_image, image_types=image_types)

            print("\n🎬 ÉTAPE 4 — Assemblage vidéo + audio...")
            video_finale = assembler_video(
                chemins_images=chemins_images,
                histoire=histoire,
                chemin_voix=chemin_voix,
                mood=mood,
                durees_phrases=durees_phrases,
                nom_base=run_id,
                timestamps_par_phrase=timestamps_par_phrase,
            )
    except Exception as e:
        print(f"❌ ÉTAPE 3/4 — Erreur génération/assemblage : {e}")
        traceback.print_exc()
        vider_cache_images()
        return None

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 6 — PUBLICATION TIKTOK
    # ══════════════════════════════════════════════════════════════════════
    hashtags_str        = " ".join(hashtags)
    description_tiktok  = f"{description} {hashtags_str}".strip() if description else hashtags_str
    publish_to_tiktok(video_path=video_finale, description=description_tiktok)

    # ── Résumé final ───────────────────────────────────────────────────────
    duree_pipeline = round(time.time() - debut, 1)
    minutes = int(duree_pipeline // 60)
    secondes = int(duree_pipeline % 60)

    print("\n╔══════════════════════════════════════╗")
    print("║              ✨ TERMINÉ !             ║")
    print("╚══════════════════════════════════════╝")
    print(f"  Mood       : {mood}")
    print(f"  Durée      : {minutes}m {secondes}s")
    print(f"  Fichier    : {video_finale}")
    if titre:
        print(f"  Titre      : {titre}")
    if description_tiktok:
        print(f"  Caption    : {description_tiktok[:80]}{'...' if len(description_tiktok) > 80 else ''}")
    print("─────────────────────────────────────")

    vider_cache_images()
    return video_finale


# ===== LANCEMENT =====
if __name__ == "__main__":
    # Vérifie les musiques disponibles avant de lancer
    lister_musiques()
    print()

    # Lance la génération
    creer_tiktok(
        theme          = THEME,
        style_histoire = STYLE_HISTOIRE,
        style_image    = STYLE_IMAGE,
        nb_phrases_min = NB_PHRASES_MIN,
        nb_phrases_max = NB_PHRASES_MAX,
    )