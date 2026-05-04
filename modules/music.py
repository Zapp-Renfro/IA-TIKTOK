# ==========================================
# modules/music.py — Sélection musique par mood
# Pioche aléatoirement dans le dossier du mood détecté
# ==========================================

import os
import random
from config import MUSIC_ROOT, MOODS_DISPONIBLES, VOLUME_MUSIQUE, VOLUME_VOIX, FFMPEG_PATH


def get_musique_par_mood(mood):
    """
    Sélectionne aléatoirement un fichier MP3 dans le dossier du mood.

    Structure attendue :
        music/
            sad/        ← fichiers .mp3
            epic/
            romantic/
            mysterious/

    Args:
        mood : str — mood détecté par le LLM (doit être dans MOODS_DISPONIBLES)

    Returns:
        str  : chemin vers le fichier MP3 sélectionné
        None : si aucun fichier trouvé
    """
    if mood not in MOODS_DISPONIBLES:
        print(f"⚠️ Mood '{mood}' non reconnu, fallback sur '{MOODS_DISPONIBLES[0]}'")
        mood = MOODS_DISPONIBLES[0]

    dossier_mood = os.path.join(MUSIC_ROOT, mood)

    if not os.path.exists(dossier_mood):
        print(f"⚠️ Dossier musique non trouvé : {dossier_mood}")
        return None

    # Liste tous les MP3 disponibles dans le dossier
    fichiers = [
        f for f in os.listdir(dossier_mood)
        if f.lower().endswith(".mp3")
    ]

    if not fichiers:
        print(f"⚠️ Aucun fichier MP3 dans : {dossier_mood}")
        return None

    choix = random.choice(fichiers)
    chemin = os.path.join(dossier_mood, choix)
    print(f"🎵 Musique sélectionnée ({mood}) : {choix}")
    return chemin


def fusionner_audio_video(video_path, voix_path, output_path, mood=None):
    """
    Fusionne la vidéo muette + la voix + la musique (optionnelle) via ffmpeg.

    Args:
        video_path  : chemin vers la vidéo muette (.mp4)
        voix_path   : chemin vers la voix (.mp3)
        output_path : chemin de sortie de la vidéo finale (.mp4)
        mood        : mood pour sélectionner la musique (None = sans musique)
    """
    import subprocess
    from config import AVEC_MUSIQUE

    musique_path = None
    if AVEC_MUSIQUE and mood:
        musique_path = get_musique_par_mood(mood)

    if musique_path and os.path.exists(musique_path):
        # ── Avec musique ───────────────────────────────────────────────────
        print(f"🎵 Fusion avec musique ({mood})...")
        subprocess.run([
            FFMPEG_PATH, "-y",
            "-i", video_path,
            "-i", voix_path,
            "-i", musique_path,
            "-filter_complex",
            (
                f"[1:a]volume={VOLUME_VOIX}[voix];"
                f"[2:a]volume={VOLUME_MUSIQUE}[musique];"
                f"[voix][musique]amix=inputs=2:duration=first[audio_final]"
            ),
            "-map", "0:v",
            "-map", "[audio_final]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ], check=True)

    else:
        # ── Sans musique ───────────────────────────────────────────────────
        if AVEC_MUSIQUE and mood:
            print("⚠️ Musique non trouvée, export sans musique.")
        else:
            print("🔇 Export sans musique.")

        subprocess.run([
            FFMPEG_PATH, "-y",
            "-i", video_path,
            "-i", voix_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path
        ], check=True)

    print(f"✅ Vidéo finale : {output_path}")


def lister_musiques():
    """
    Affiche toutes les musiques disponibles par mood.
    Utile pour vérifier la structure du dossier music/.
    """
    print(f"🎵 Musiques disponibles dans '{MUSIC_ROOT}/' :")
    print("─────────────────────────────────────")

    total = 0
    for mood in MOODS_DISPONIBLES:
        dossier = os.path.join(MUSIC_ROOT, mood)
        if os.path.exists(dossier):
            fichiers = [f for f in os.listdir(dossier) if f.lower().endswith(".mp3")]
            print(f"  {mood:15} → {len(fichiers)} fichier(s)")
            for f in fichiers:
                print(f"      - {f}")
            total += len(fichiers)
        else:
            print(f"  {mood:15} → ⚠️ dossier manquant")

    print("─────────────────────────────────────")
    print(f"  Total : {total} fichier(s)")


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    # Affiche la liste complète des musiques disponibles
    lister_musiques()

    print()

    # Test de sélection par mood
    for mood in MOODS_DISPONIBLES:
        chemin = get_musique_par_mood(mood)
        if chemin:
            print(f"  ✅ {mood} → {chemin}")
        else:
            print(f"  ❌ {mood} → aucune musique trouvée")