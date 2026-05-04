# ==========================================
# modules/voice.py — Synthèse vocale
# Backends disponibles :
#   kokoro     → local, haute qualité, recommandé  (pip install kokoro soundfile)
#   edge       → Edge TTS, gratuit, qualité basique
#   elevenlabs → API payante, qualité maximale
# ==========================================

import os
import asyncio
from config import (
    MODE_VOIX,
    KOKORO_VOICE, KOKORO_SPEED,
    ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID,
    EDGE_VOICE, DOSSIERS
)

_kokoro_model  = None  # cache — évite de recharger le modèle à chaque phrase
_stable_model  = None  # cache stable-ts — chargé une seule fois


def generate_voice(texte, nom_fichier="voix"):
    """
    Génère un fichier audio à partir d'un texte.
    Le backend est défini par MODE_VOIX dans config.py.

    Args:
        texte       : texte complet à synthétiser
        nom_fichier : nom du fichier de sortie (sans extension)

    Returns:
        str : chemin vers le fichier audio généré (.wav pour kokoro*, .mp3 sinon)
    """
    if MODE_VOIX in ("kokoro", "kokoro-onnx"):
        chemin = f"{DOSSIERS['voix']}/{nom_fichier}.wav"
        if MODE_VOIX == "kokoro-onnx":
            _generate_kokoro_onnx(texte, chemin)
        else:
            _generate_kokoro(texte, chemin)
    elif MODE_VOIX == "elevenlabs":
        chemin = f"{DOSSIERS['voix']}/{nom_fichier}.mp3"
        _generate_elevenlabs(texte, chemin)
    elif MODE_VOIX == "edge":
        chemin = f"{DOSSIERS['voix']}/{nom_fichier}.mp3"
        _generate_edge(texte, chemin)
    else:
        raise ValueError(f"MODE_VOIX invalide : '{MODE_VOIX}' — utilise 'kokoro-onnx', 'edge' ou 'elevenlabs'")

    print(f"✅ Voix générée : {chemin} ({MODE_VOIX})")
    return chemin


# ===== BACKENDS =====

def _generate_kokoro_onnx(texte, chemin):
    """
    Synthèse via Kokoro ONNX (local, haute qualité, sans spacy/thinc).
    Le modèle est chargé une seule fois puis gardé en mémoire (_kokoro_model).
    """
    global _kokoro_model
    import soundfile as sf
    from kokoro_onnx import Kokoro
    import urllib.request

    model_dir   = "models/kokoro"
    os.makedirs(model_dir, exist_ok=True)

    model_path  = os.path.join(model_dir, "kokoro-v1.0.onnx")
    voices_path = os.path.join(model_dir, "voices-v1.0.bin")
    base_url    = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

    if not os.path.exists(model_path):
        print("   📥 Téléchargement kokoro-v1.0.onnx (~310 MB)...")
        urllib.request.urlretrieve(f"{base_url}/kokoro-v1.0.onnx", model_path)
        print("   ✅ Modèle téléchargé")

    if not os.path.exists(voices_path):
        print("   📥 Téléchargement voices-v1.0.bin (~30 MB)...")
        urllib.request.urlretrieve(f"{base_url}/voices-v1.0.bin", voices_path)
        print("   ✅ Voix téléchargées")

    if _kokoro_model is None:
        _kokoro_model = Kokoro(model_path, voices_path)

    lang = "en-gb" if KOKORO_VOICE.startswith("b") else "en-us"
    samples, sample_rate = _kokoro_model.create(texte, voice=KOKORO_VOICE, speed=KOKORO_SPEED, lang=lang)
    sf.write(chemin, samples, sample_rate)


def _generate_kokoro(texte, chemin):
    """
    Synthèse via Kokoro TTS (local, haute qualité).
    Installe avec : pip install kokoro soundfile

    La langue est déduite automatiquement du préfixe de la voix :
      am_* / af_* → American English  (lang_code='a')
      bm_* / bf_* → British English   (lang_code='b')
    """
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    # Détection automatique de la langue depuis le nom de la voix
    lang_code = KOKORO_VOICE[0]   # 'a' = American | 'b' = British

    pipe   = KPipeline(lang_code=lang_code)
    chunks = []

    for _, _, audio in pipe(texte, voice=KOKORO_VOICE, speed=1.0):
        chunks.append(audio)

    if not chunks:
        raise RuntimeError("Kokoro n'a produit aucun audio — vérifie le texte d'entrée")

    audio_complet = np.concatenate(chunks)
    sf.write(chemin, audio_complet, samplerate=24000)


def _generate_elevenlabs(texte, chemin):
    """Synthèse via ElevenLabs API."""
    from elevenlabs.client import ElevenLabs
    from elevenlabs import save

    client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
    audio_bytes = client.text_to_speech.convert(
        text=texte,
        voice_id=ELEVENLABS_VOICE_ID,
        model_id="eleven_multilingual_v2",
        output_format="mp3_44100_128"
    )
    save(audio_bytes, chemin)


def _generate_edge(texte, chemin):
    """Synthèse via Edge TTS (gratuit, local)."""
    import edge_tts

    async def _generer():
        communicate = edge_tts.Communicate(texte, voice=EDGE_VOICE)
        await communicate.save(chemin)

    try:
        import nest_asyncio
        nest_asyncio.apply()
        asyncio.run(_generer())
    except RuntimeError:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_generer())


def align_words(texte, chemin_audio):
    """
    Retourne les timestamps mot par mot via stable-ts (forced alignment).
    Le modèle Whisper tiny (~75 MB) est chargé une seule fois en cache.

    Args:
        texte        : phrase à aligner
        chemin_audio : chemin vers le fichier .wav du segment

    Returns:
        list[dict] : [{"word": "That's", "start": 0.0, "end": 0.45}, ...]
        None       : si stable-ts non disponible ou alignement échoué
    """
    global _stable_model
    try:
        import stable_whisper
        if _stable_model is None:
            print("   📥 Chargement Whisper tiny pour l'alignement...")
            _stable_model = stable_whisper.load_model("tiny")
            print("   ✅ Whisper tiny chargé")

        result = _stable_model.align(chemin_audio, texte, language="en")
        words = []
        for seg in result.segments:
            for w in seg.words:
                mot = w.word.strip()
                if mot:
                    words.append({"word": mot, "start": w.start, "end": w.end})
        return words if words else None

    except ImportError:
        return None
    except Exception as e:
        print(f"   ⚠️ Alignement échoué : {e}")
        return None


def get_duree_audio(chemin):
    """
    Retourne la durée en secondes d'un fichier audio.

    Args:
        chemin : chemin vers le fichier audio (.mp3 ou .wav)

    Returns:
        float : durée en secondes
    """
    from moviepy import AudioFileClip
    clip  = AudioFileClip(chemin)
    duree = clip.duration
    clip.close()
    return duree


def generate_voice_segmente(phrases, nom_base="voix_finale"):
    """
    Génère un fichier audio par phrase pour une synchronisation exacte,
    puis les concatène en un seul fichier.

    Utilise le modèle Kokoro mis en cache — une seule initialisation pour
    toutes les phrases.

    Args:
        phrases  : list[str] — une phrase par segment vidéo
        nom_base : préfixe des fichiers générés

    Returns:
        tuple(str, list[float]) :
            - chemin vers le fichier audio concaténé
            - liste des durées réelles en secondes (une par phrase)
    """
    from tqdm import tqdm

    chemins    = []
    timestamps = []
    for i, phrase in enumerate(tqdm(phrases, desc="🎙️  Phrases", unit="phrase")):
        chemin_seg = generate_voice(phrase, nom_fichier=f"{nom_base}_seg{i}")
        duree_seg  = get_duree_audio(chemin_seg)
        tqdm.write(f"   ⏱️  Phrase {i + 1}/{len(phrases)} : {round(duree_seg, 2)}s")
        chemins.append(chemin_seg)
        # Alignement mot par mot uniquement pour les fichiers .wav (kokoro)
        if chemin_seg.endswith(".wav"):
            wt = align_words(phrase, chemin_seg)
            timestamps.append(wt)
        else:
            timestamps.append(None)

    durees = [get_duree_audio(c) for c in chemins]
    ext    = os.path.splitext(chemins[0])[1].lower()

    chemin_final = f"{DOSSIERS['voix']}/{nom_base}{ext}"

    if ext == ".wav":
        import soundfile as sf
        import numpy as np
        arrays, samplerate = [], None
        for c in chemins:
            data, sr = sf.read(c)
            arrays.append(data)
            samplerate = sr
        sf.write(chemin_final, np.concatenate(arrays, axis=0), samplerate)
    else:
        # MP3 (edge / elevenlabs) : concaténation via ffmpeg
        import subprocess
        from config import FFMPEG_PATH
        liste_path = f"{DOSSIERS['voix']}/_concat_list.txt"
        with open(liste_path, "w", encoding="utf-8") as f:
            for c in chemins:
                f.write(f"file '{os.path.abspath(c)}'\n")
        subprocess.run([
            FFMPEG_PATH, "-y", "-f", "concat", "-safe", "0",
            "-i", liste_path, "-c", "copy", chemin_final,
        ], check=True, capture_output=True)
        os.remove(liste_path)

    nb_alignes = sum(1 for t in timestamps if t is not None)
    print(f"✅ Voix segmentée : {chemin_final}  (total {round(sum(durees), 2)}s)")
    print(f"   🎯 Alignement  : {nb_alignes}/{len(phrases)} phrases alignées mot par mot")
    return chemin_final, durees, timestamps


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    from config import MODE_VOIX, KOKORO_VOICE, EDGE_VOICE, ELEVENLABS_VOICE_ID

    print(f"🎙️ Mode voix : {MODE_VOIX}")
    if MODE_VOIX in ("kokoro", "kokoro-onnx"):
        print(f"   Voix Kokoro : {KOKORO_VOICE}")
    elif MODE_VOIX == "edge":
        print(f"   Voix Edge   : {EDGE_VOICE}")
    else:
        print(f"   Voice ID    : {ELEVENLABS_VOICE_ID}")
    print("─────────────────────────────────────")

    texte_test = (
        "That's the story of a soldier who came back home after the war. "
        "He walked through the ruins of his city, searching for something familiar. "
        "But the streets he once knew were gone, replaced by silence and ash. "
        "Only a single flower remained, growing between the broken stones."
    )

    print("🎙️ Génération de la voix test...")
    chemin = generate_voice(texte_test, nom_fichier="voix_test")
    duree  = get_duree_audio(chemin)
    print(f"⏱️  Durée : {round(duree, 2)} secondes")
