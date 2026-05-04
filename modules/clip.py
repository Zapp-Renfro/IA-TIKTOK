# ==========================================
# modules/clip.py — Génération de clips text-to-video
# Modèle : CogVideoX-5b (THUDM)
# pip install diffusers  (déjà installé pour SDXL)
# ==========================================

import os
import torch
import numpy as np
from PIL import Image

from config import (
    T2V_MODEL, T2V_NUM_FRAMES, T2V_STEPS, T2V_GUIDANCE_SCALE,
    T2V_FPS_GENERATION, WIDTH_FINAL, HEIGHT_FINAL, DOSSIERS,
)

_pipe = None


def charger_modele_t2v():
    """Charge CogVideoX-5b en mémoire (lazy, une seule fois)."""
    global _pipe
    if _pipe is not None:
        return _pipe

    from diffusers import CogVideoXPipeline
    print(f"⏳ Chargement CogVideoX ({T2V_MODEL})...")
    _pipe = CogVideoXPipeline.from_pretrained(
        T2V_MODEL,
        torch_dtype=torch.bfloat16,
    )
    # CPU offload : réduit l'usage VRAM en déchargeant les couches inutilisées sur RAM
    _pipe.enable_model_cpu_offload()
    _pipe.vae.enable_tiling()
    print("✅ Modèle text-to-video chargé")
    return _pipe


def _resize_crop_pil(frame_pil, target_w, target_h):
    """
    Redimensionne et center-crop une frame PIL vers target_w × target_h.
    Le ratio source (2:3) → cible (9:16) est corrigé par crop latéral.
    """
    src_w, src_h = frame_pil.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w = int(src_w * scale)
    new_h = int(src_h * scale)
    scaled = frame_pil.resize((new_w, new_h), Image.LANCZOS)
    left   = (new_w - target_w) // 2
    top    = (new_h - target_h) // 2
    return scaled.crop((left, top, left + target_w, top + target_h))


def _exporter_mp4(frames_pil, output_path):
    """Exporte une liste de frames PIL en MP4 via MoviePy."""
    from moviepy import ImageSequenceClip
    frames_np = [np.array(f) for f in frames_pil]
    clip = ImageSequenceClip(frames_np, fps=T2V_FPS_GENERATION)
    clip.write_videofile(output_path, codec="libx264", audio=False, logger=None)
    clip.close()


def generer_clip(prompt, index, style="cinematic illustration"):
    """
    Génère un clip vidéo depuis un prompt texte avec CogVideoX-5b.

    Args:
        prompt : description visuelle du clip
        index  : index dans la séquence (0-3) — pour le nommage
        style  : style artistique global (ajouté au prompt)

    Returns:
        str : chemin vers le clip .mp4 final (WIDTH_FINAL × HEIGHT_FINAL)
    """
    pipe = charger_modele_t2v()

    prompt_complet = f"{style}, cinematic lighting, high quality, sharp focus. {prompt}"
    neg_prompt     = "blurry, low quality, distorted, ugly, bad anatomy, watermark, text, logo"

    print(f"  🎥 Clip [{index + 1}/{T2V_NUM_FRAMES} frames] — {prompt[:60]}...")

    output     = pipe(
        prompt=prompt_complet,
        negative_prompt=neg_prompt,
        height=480,
        width=720,
        num_frames=T2V_NUM_FRAMES,
        num_inference_steps=T2V_STEPS,
        guidance_scale=T2V_GUIDANCE_SCALE,
    )
    frames_pil = output.frames[0]  # list[PIL.Image] — 480×720, 2:3

    # Resize + center-crop vers 1080×1920 (9:16)
    frames_resized = [_resize_crop_pil(f, WIDTH_FINAL, HEIGHT_FINAL) for f in frames_pil]

    chemin_clip = f"{DOSSIERS['images']}/clip_{index}.mp4"
    _exporter_mp4(frames_resized, chemin_clip)

    print(f"  ✅ Clip [{index + 1}] → {chemin_clip}")
    return chemin_clip


def generer_sequence_clips(prompts, style="cinematic illustration"):
    """
    Génère un clip vidéo pour chaque prompt de la séquence.

    Args:
        prompts : list[str] — descriptions visuelles (une par phrase)
        style   : style artistique global

    Returns:
        list[str] : chemins vers les clips .mp4 (dans output/images/)
    """
    clips = []
    for i, prompt in enumerate(prompts):
        clip = generer_clip(prompt, i, style)
        clips.append(clip)
    print(f"✅ {len(clips)} clips générés")
    return clips


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    from config import STYLE_IMAGE

    prompts_test = [
        "A majestic mountain landscape at dawn, mist covering the valleys",
        "A warrior standing alone in a battlefield, looking at the horizon",
        "Close-up of ancient ruins overgrown with vines, golden hour lighting",
        "A lone figure walking away into a vast desert at sunset",
    ]

    print("🧪 TEST GÉNÉRATION CLIPS TEXT-TO-VIDEO")
    print("─────────────────────────────────────")
    charger_modele_t2v()
    clips = generer_sequence_clips(prompts_test, style=STYLE_IMAGE)
    print("\n📁 Clips générés :")
    for i, c in enumerate(clips):
        print(f"   clip_{i}: {c}")
