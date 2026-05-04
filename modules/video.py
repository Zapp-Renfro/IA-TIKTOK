# ==========================================
# modules/video.py — Assemblage vidéo final
# Ken Burns varié (zoom/pan) + transitions crossfade + sous-titres
# ==========================================

import os
from moviepy import concatenate_videoclips, AudioFileClip
from tqdm import tqdm
from config import (
    FPS, CODEC, DOSSIERS,
    TRANSITION_DUREE, KEN_BURNS_SEQUENCE
)
from modules.subtitle import creer_segment_sous_titres


def creer_segment(image_path, phrase, duree, index=0, word_timestamps=None):
    """
    Crée un segment complet : Ken Burns + sous-titres mot par mot.
    Le type de Ken Burns est choisi automatiquement par cycle selon l'index.

    Args:
        image_path       : chemin vers l'image du segment
        phrase           : phrase de l'histoire pour ce segment
        duree            : durée du segment en secondes
        index            : index du segment (0, 1, 2, 3...) — détermine le type Ken Burns
        word_timestamps  : list[dict] | None — timestamps mot par mot de stable-ts

    Returns:
        VideoClip : segment prêt à être assemblé
    """
    kb_type = KEN_BURNS_SEQUENCE[index % len(KEN_BURNS_SEQUENCE)]
    return creer_segment_sous_titres(image_path, phrase, duree, ken_burns=kb_type, word_timestamps=word_timestamps)


def assembler_video(chemins_images, histoire, chemin_voix, mood=None, durees_phrases=None, nom_base=None, timestamps_par_phrase=None):
    """
    Orchestre l'assemblage complet de la vidéo finale :
    1. Calcule la durée par phrase depuis la voix
    2. Crée chaque segment (Ken Burns + sous-titres)
    3. Applique les transitions crossfade entre segments
    4. Exporte la vidéo muette
    5. Fusionne avec voix + musique via ffmpeg

    Args:
        chemins_images : list[str] — chemins vers les images
        histoire       : list[str] — phrases de l'histoire
        chemin_voix    : str       — chemin vers le fichier voix (.mp3 ou .wav)
        mood           : str       — mood pour la sélection musicale

    Returns:
        str : chemin vers la vidéo finale
    """
    from modules.music import fusionner_audio_video

    # ── Durée par phrase ───────────────────────────────────────────────────
    audio        = AudioFileClip(chemin_voix)
    duree_totale = audio.duration
    audio.close()

    if durees_phrases and len(durees_phrases) == len(histoire):
        durees = list(durees_phrases)
        print(f"⏱️  Durée totale voix  : {round(duree_totale, 2)}s  (sync exacte par phrase)")
        for i, d in enumerate(durees):
            print(f"       phrase {i + 1} → {round(d, 2)}s")
    else:
        durees = [duree_totale / len(histoire)] * len(histoire)
        print(f"⏱️  Durée totale voix  : {round(duree_totale, 2)}s  (répartition égale)")
        print(f"⏱️  Durée par phrase   : {round(durees[0], 2)}s")

    # Compense le raccourcissement dû aux crossfades (padding=-TRANSITION_DUREE × N-1)
    # Sans ça, la vidéo est plus courte que l'audio et ffmpeg coupe la fin de l'histoire
    if TRANSITION_DUREE > 0 and len(durees) > 1:
        compensation = TRANSITION_DUREE * (len(durees) - 1)
        durees[-1] += compensation
        print(f"⏱️  Compensation crossfade : +{round(compensation, 2)}s sur le dernier segment")

    print(f"🎞️  Ken Burns sequence : {KEN_BURNS_SEQUENCE}")
    print(f"🔀  Transition         : {TRANSITION_DUREE}s crossfade")
    print("─────────────────────────────────────")

    # ── Création des segments ──────────────────────────────────────────────
    print("🎬 Création des segments...")
    segments = []

    for i, (chemin_img, phrase) in enumerate(tqdm(zip(chemins_images, histoire), total=len(histoire), desc="🎬 Segments", unit="seg")):
        kb = KEN_BURNS_SEQUENCE[i % len(KEN_BURNS_SEQUENCE)]
        wt = timestamps_par_phrase[i] if timestamps_par_phrase and i < len(timestamps_par_phrase) else None
        tqdm.write(f"  [{i+1}/{len(histoire)}] [{kb}] {round(durees[i], 2)}s  {phrase[:40]}...")
        segment = creer_segment(chemin_img, phrase, durees[i], index=i, word_timestamps=wt)
        segments.append(segment)

    # ── Transitions crossfade ──────────────────────────────────────────────
    # CrossFadeOut sur clip[i] + CrossFadeIn sur clip[i+1]
    # → fondu symétrique : le clip sortant s'efface pendant que l'entrant apparaît
    if TRANSITION_DUREE > 0 and len(segments) > 1:
        print(f"\n✨ Application des transitions ({TRANSITION_DUREE}s crossfade symétrique)...")
        try:
            from moviepy.video.fx import CrossFadeIn, CrossFadeOut
            segments_faded = []
            for i, seg in enumerate(segments):
                effects = []
                if i > 0:
                    effects.append(CrossFadeIn(TRANSITION_DUREE))
                if i < len(segments) - 1:
                    effects.append(CrossFadeOut(TRANSITION_DUREE))
                segments_faded.append(seg.with_effects(effects) if effects else seg)
            video = concatenate_videoclips(
                segments_faded,
                method="compose",
                padding=-TRANSITION_DUREE
            )
        except ImportError:
            print("⚠️  CrossFade non disponible, assemblage sans transition")
            video = concatenate_videoclips(segments, method="compose")
    else:
        video = concatenate_videoclips(segments, method="compose")

    # ── Export vidéo muette ────────────────────────────────────────────────
    nom          = f"tiktok_{nom_base}" if nom_base else "tiktok_final"
    video_temp   = f"{DOSSIERS['video']}/temp_mute.mp4"
    video_finale = f"{DOSSIERS['video']}/{nom}.mp4"

    print(f"\n💾 Export vidéo muette → {video_temp}")
    video.write_videofile(
        video_temp,
        fps=FPS,
        codec=CODEC,
        audio=False,
        logger=None,
    )

    # ── Fusion audio ───────────────────────────────────────────────────────
    print("\n🎵 Fusion audio...")
    fusionner_audio_video(
        video_path=video_temp,
        voix_path=chemin_voix,
        output_path=video_finale,
        mood=mood,
    )

    # ── Nettoyage ──────────────────────────────────────────────────────────
    if os.path.exists(video_temp):
        os.remove(video_temp)
        print("🗑️  Fichier temporaire supprimé")

    return video_finale


# ==========================================
# ASSEMBLAGE TEXT-TO-VIDEO
# ==========================================

def assembler_video_clips(chemins_clips, histoire, chemin_voix, mood=None,
                           durees_phrases=None, nom_base=None, timestamps_par_phrase=None):
    """
    Orchestre l'assemblage de la vidéo finale en mode text-to-video :
    chaque segment provient d'un clip .mp4 généré par CogVideoX
    (pas de Ken Burns — le clip a déjà son propre mouvement).

    Args:
        chemins_clips  : list[str] — chemins vers les clips .mp4
        histoire       : list[str] — phrases de l'histoire
        chemin_voix    : str       — chemin vers le fichier voix (.mp3 ou .wav)
        mood           : str       — mood pour la sélection musicale
        durees_phrases : list[float] | None — durée exacte par phrase
        nom_base       : str       — suffixe pour le nommage du fichier
        timestamps_par_phrase : list | None — timestamps mot par mot (stable-ts)

    Returns:
        str : chemin vers la vidéo finale
    """
    from modules.music    import fusionner_audio_video
    from modules.subtitle import creer_segment_sous_titres_clip

    # ── Durée par phrase ───────────────────────────────────────────────────
    audio        = AudioFileClip(chemin_voix)
    duree_totale = audio.duration
    audio.close()

    if durees_phrases and len(durees_phrases) == len(histoire):
        durees = list(durees_phrases)
        print(f"⏱️  Durée totale voix  : {round(duree_totale, 2)}s  (sync exacte par phrase)")
        for i, d in enumerate(durees):
            print(f"       phrase {i + 1} → {round(d, 2)}s")
    else:
        durees = [duree_totale / len(histoire)] * len(histoire)
        print(f"⏱️  Durée totale voix  : {round(duree_totale, 2)}s  (répartition égale)")

    if TRANSITION_DUREE > 0 and len(durees) > 1:
        compensation = TRANSITION_DUREE * (len(durees) - 1)
        durees[-1]  += compensation
        print(f"⏱️  Compensation crossfade : +{round(compensation, 2)}s sur le dernier segment")

    print(f"🔀  Transition : {TRANSITION_DUREE}s crossfade")
    print("─────────────────────────────────────")

    # ── Création des segments avec sous-titres ─────────────────────────────
    print("🎬 Création des segments text-to-video...")
    segments = []

    for i, (clip_path, phrase) in enumerate(tqdm(zip(chemins_clips, histoire), total=len(histoire), desc="🎥 Segments", unit="seg")):
        wt = timestamps_par_phrase[i] if timestamps_par_phrase and i < len(timestamps_par_phrase) else None
        tqdm.write(f"  [{i+1}/{len(histoire)}] {round(durees[i], 2)}s  {phrase[:40]}...")
        segment = creer_segment_sous_titres_clip(clip_path, phrase, durees[i], word_timestamps=wt)
        segments.append(segment)

    # ── Transitions crossfade ──────────────────────────────────────────────
    if TRANSITION_DUREE > 0 and len(segments) > 1:
        print(f"\n✨ Application des transitions ({TRANSITION_DUREE}s crossfade)...")
        try:
            from moviepy.video.fx import CrossFadeIn, CrossFadeOut
            segments_faded = []
            for i, seg in enumerate(segments):
                effects = []
                if i > 0:
                    effects.append(CrossFadeIn(TRANSITION_DUREE))
                if i < len(segments) - 1:
                    effects.append(CrossFadeOut(TRANSITION_DUREE))
                segments_faded.append(seg.with_effects(effects) if effects else seg)
            video = concatenate_videoclips(segments_faded, method="compose", padding=-TRANSITION_DUREE)
        except ImportError:
            print("⚠️  CrossFade non disponible, assemblage sans transition")
            video = concatenate_videoclips(segments, method="compose")
    else:
        video = concatenate_videoclips(segments, method="compose")

    # ── Export vidéo muette ────────────────────────────────────────────────
    nom          = f"tiktok_{nom_base}" if nom_base else "tiktok_final_t2v"
    video_temp   = f"{DOSSIERS['video']}/temp_mute.mp4"
    video_finale = f"{DOSSIERS['video']}/{nom}.mp4"

    print(f"\n💾 Export vidéo muette → {video_temp}")
    video.write_videofile(video_temp, fps=FPS, codec=CODEC, audio=False, logger=None)

    # ── Fusion audio ───────────────────────────────────────────────────────
    print("\n🎵 Fusion audio...")
    fusionner_audio_video(
        video_path=video_temp,
        voix_path=chemin_voix,
        output_path=video_finale,
        mood=mood,
    )

    if os.path.exists(video_temp):
        os.remove(video_temp)
        print("🗑️  Fichier temporaire supprimé")

    return video_finale


# ==========================================
# ASSEMBLAGE FORMAT QUIZ
# ==========================================

def _creer_silence_wav(chemin, duree, samplerate=44100, channels=2):
    """Génère un fichier WAV silencieux de la durée indiquée."""
    import wave
    import array as arr

    nb_samples = int(duree * samplerate)
    with wave.open(chemin, 'w') as f:
        f.setnchannels(channels)
        f.setsampwidth(2)   # 16-bit
        f.setframerate(samplerate)
        f.writeframes(arr.array('h', [0] * nb_samples * channels).tobytes())


def _concatener_audio_ffmpeg(chemins_audio, output_path):
    """Concatène plusieurs fichiers audio en un seul via ffmpeg concat filter."""
    import subprocess
    from config import FFMPEG_PATH

    inputs     = []
    for p in chemins_audio:
        inputs += ["-i", p]

    n          = len(chemins_audio)
    filter_str = "".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1[out]"

    subprocess.run([
        FFMPEG_PATH, "-y",
        *inputs,
        "-filter_complex", filter_str,
        "-map", "[out]",
        output_path,
    ], check=True, capture_output=True)

    print(f"   ✅ Audio composite : {output_path}")


def assembler_video_quiz(title_clip, chemins_images, noms_armures, mood=None):
    """
    Orchestre l'assemblage d'une vidéo au format quiz (sans voix) :
    [Title Card] + [Armure 1 — titre centré] + ... + [Armure N]

    Chaque segment item affiche le titre de l'item en grand sur l'image.
    Piste audio : musique seule (pas de voix).

    Args:
        title_clip     : VideoClip PIL — le title card (avec image de fond thème)
        chemins_images : list[str]     — chemins des images générées (une par armure)
        noms_armures   : list[str]     — noms des armures (titre affiché sur l'image)
        mood           : str           — mood pour la sélection musicale

    Returns:
        str : chemin vers la vidéo finale
    """
    import subprocess
    from modules.subtitle import creer_segment_titre
    from modules.music    import get_musique_par_mood
    from config import (
        FPS, CODEC, DOSSIERS,
        TRANSITION_DUREE, KEN_BURNS_SEQUENCE,
        AVEC_MUSIQUE, VOLUME_MUSIQUE, FFMPEG_PATH,
        QUIZ_TITLE_DUREE, QUIZ_ITEM_DUREE,
    )

    print(f"⏱️  Title card  : {QUIZ_TITLE_DUREE}s")
    for i, nom in enumerate(noms_armures):
        print(f"⏱️  Item [{i+1}]    : {QUIZ_ITEM_DUREE}s — {nom}")
    print("─────────────────────────────────────")

    # ── Segments vidéo ───────────────────────────────────────────────────────
    print("🎬 Création des segments items...")
    segments = [title_clip]

    for i, (chemin_img, nom) in enumerate(zip(chemins_images, noms_armures)):
        kb  = KEN_BURNS_SEQUENCE[i % len(KEN_BURNS_SEQUENCE)]
        print(f"  [{i+1}/{len(chemins_images)}] [{kb}] {nom}")
        seg = creer_segment_titre(chemin_img, nom, QUIZ_ITEM_DUREE, ken_burns=kb)
        segments.append(seg)

    # ── Transitions crossfade ─────────────────────────────────────────────
    if TRANSITION_DUREE > 0 and len(segments) > 1:
        print(f"\n✨ Transitions ({TRANSITION_DUREE}s)...")
        try:
            from moviepy.video.fx import CrossFadeIn, CrossFadeOut
            segs_faded = []
            for i, seg in enumerate(segments):
                effects = []
                if i > 0:
                    effects.append(CrossFadeIn(TRANSITION_DUREE))
                if i < len(segments) - 1:
                    effects.append(CrossFadeOut(TRANSITION_DUREE))
                segs_faded.append(seg.with_effects(effects) if effects else seg)
            video = concatenate_videoclips(
                segs_faded, method="compose", padding=-TRANSITION_DUREE
            )
        except ImportError:
            video = concatenate_videoclips(segments, method="compose")
    else:
        video = concatenate_videoclips(segments, method="compose")

    # ── Export vidéo muette ──────────────────────────────────────────────────
    video_temp   = f"{DOSSIERS['video']}/temp_quiz_mute.mp4"
    video_finale = f"{DOSSIERS['video']}/quiz_final.mp4"

    print(f"\n💾 Export vidéo muette...")
    video.write_videofile(video_temp, fps=FPS, codec=CODEC, audio=False, logger=None)

    # ── Fusion musique ───────────────────────────────────────────────────────
    print("\n🎵 Ajout musique...")
    musique_path = None
    if AVEC_MUSIQUE and mood:
        musique_path = get_musique_par_mood(mood)

    if musique_path and os.path.exists(musique_path):
        subprocess.run([
            FFMPEG_PATH, "-y",
            "-i", video_temp,
            "-i", musique_path,
            "-filter_complex",
            f"[1:a]volume={VOLUME_MUSIQUE}[audio]",
            "-map", "0:v",
            "-map", "[audio]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            video_finale,
        ], check=True)
    else:
        # Pas de musique : renommer le fichier muet en fichier final
        os.replace(video_temp, video_finale)
        video_temp = None   # ne pas supprimer — déjà renommé

    # ── Nettoyage ────────────────────────────────────────────────────────────
    if video_temp and os.path.exists(video_temp):
        os.remove(video_temp)
    print("🗑️  Fichiers temporaires supprimés")

    print(f"✅ Vidéo quiz finale : {video_finale}")
    return video_finale


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    from config import DOSSIERS

    chemins_images = [f"{DOSSIERS['images']}/image_{i}.png" for i in range(4)]

    # Supporte .mp3 (edge/elevenlabs) et .wav (kokoro)
    chemin_voix = None
    for ext in ("wav", "mp3"):
        candidate = f"{DOSSIERS['voix']}/voix_test.{ext}"
        if os.path.exists(candidate):
            chemin_voix = candidate
            break

    manquants = [c for c in chemins_images if not os.path.exists(c)]
    if manquants or not chemin_voix:
        print("❌ Fichiers manquants pour le test :")
        for f in manquants:
            print(f"   - {f}")
        if not chemin_voix:
            print(f"   - output/voix/voix_test.wav  (ou .mp3)")
        print("👉 Lance d'abord modules/image.py et modules/voice.py")
    else:
        histoire_test = [
            "That's the story of a soldier who came back home after the war",
            "He walked through the ruins of his city, searching for something familiar",
            "But the streets he once knew were gone, replaced by silence and ash",
            "Only a single flower remained, growing between the broken stones",
        ]

        print("🧪 TEST ASSEMBLAGE VIDÉO")
        print(f"   Voix : {chemin_voix}")
        print("─────────────────────────────────────")

        video_finale = assembler_video(
            chemins_images=chemins_images,
            histoire=histoire_test,
            chemin_voix=chemin_voix,
            mood="sad",
        )
        print(f"\n✨ Vidéo finale : {video_finale}")
