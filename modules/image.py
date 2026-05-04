# ==========================================
# modules/image.py — Génération images
# SDXL base + IP-Adapter natif diffusers
# Cohérence visuelle entre toutes les images
# ==========================================

import random
from PIL import Image
from config import (
    MODELE_SDXL, IP_ADAPTER_REPO, IP_ADAPTER_SUBFOLDER, IP_ADAPTER_WEIGHTS,
    WIDTH, HEIGHT, WIDTH_FINAL, HEIGHT_FINAL,
    INFERENCE_STEPS, GUIDANCE_SCALE, IP_ADAPTER_SCALE,
    UPSCALE_METHOD, AVEC_REFINER, DOSSIERS
)

# ===== ÉTAT GLOBAL =====
_pipe                 = None
_refiner              = None
_image_ancre          = None
_realesrgan_upsampler = None


# ===== CHARGEMENT =====

def charger_modele():
    """
    Charge SDXL + IP-Adapter (+ Refiner si AVEC_REFINER) en mémoire.
    À appeler une seule fois au démarrage — les modèles restent en VRAM.
    """
    import torch
    from diffusers import StableDiffusionXLPipeline, DDIMScheduler

    global _pipe, _refiner

    if _pipe is not None:
        print("✅ Modèle déjà chargé en mémoire")
        return

    print("⏳ Chargement SDXL base...")

    scheduler = DDIMScheduler.from_pretrained(
        MODELE_SDXL,
        subfolder="scheduler",
        clip_sample=False,
        timestep_spacing="linspace",
        beta_schedule="scaled_linear",
        steps_offset=1,
    )

    _pipe = StableDiffusionXLPipeline.from_pretrained(
        MODELE_SDXL,
        scheduler=scheduler,
        torch_dtype=torch.bfloat16,
        add_watermarker=False,
        variant="fp16",
        use_safetensors=True,
    ).to("cuda")

    print("✅ SDXL chargé !")
    print("⏳ Chargement IP-Adapter...")

    _pipe.load_ip_adapter(
        IP_ADAPTER_REPO,
        subfolder=IP_ADAPTER_SUBFOLDER,
        weight_name=IP_ADAPTER_WEIGHTS,
    )
    _pipe.set_ip_adapter_scale(IP_ADAPTER_SCALE)

    print("✅ IP-Adapter chargé !")

    if AVEC_REFINER:
        from diffusers import StableDiffusionXLImg2ImgPipeline
        print("⏳ Chargement SDXL Refiner...")
        _refiner = StableDiffusionXLImg2ImgPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-refiner-1.0",
            text_encoder_2=_pipe.text_encoder_2,
            vae=_pipe.vae,
            torch_dtype=torch.bfloat16,
            add_watermarker=False,
        ).to("cuda")
        print("✅ Refiner chargé !")

    print("─────────────────────────────────────")


# ===== UPSCALE =====

def _get_realesrgan_upsampler():
    """Charge Real-ESRGAN ×2 en mémoire (télécharge le modèle si absent)."""
    import os
    import torch
    from realesrgan import RealESRGANer
    from basicsr.archs.rrdbnet_arch import RRDBNet

    global _realesrgan_upsampler
    if _realesrgan_upsampler is not None:
        return _realesrgan_upsampler

    model_path = "models/realesrgan/RealESRGAN_x2plus.pth"
    os.makedirs("models/realesrgan", exist_ok=True)

    if not os.path.exists(model_path):
        import urllib.request
        print("⬇️  Téléchargement Real-ESRGAN (~64 MB)...")
        urllib.request.urlretrieve(
            "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
            model_path,
        )
        print("✅ Modèle Real-ESRGAN téléchargé")

    model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64,
                    num_block=23, num_grow_ch=32, scale=2)
    _realesrgan_upsampler = RealESRGANer(
        scale=2,
        model_path=model_path,
        model=model,
        tile=0,
        tile_pad=10,
        pre_pad=0,
        half=torch.cuda.is_available(),
    )
    return _realesrgan_upsampler


def _upscale_image(image):
    """Upscale l'image à WIDTH_FINAL×HEIGHT_FINAL selon UPSCALE_METHOD."""
    if UPSCALE_METHOD == "realesrgan":
        try:
            import numpy as np
            upsampler = _get_realesrgan_upsampler()
            output, _ = upsampler.enhance(np.array(image), outscale=2)
            return Image.fromarray(output).resize((WIDTH_FINAL, HEIGHT_FINAL), Image.LANCZOS)
        except Exception as e:
            print(f"⚠️  Real-ESRGAN échoué ({e}), fallback Lanczos")
    return image.resize((WIDTH_FINAL, HEIGHT_FINAL), Image.LANCZOS)


# Scale IP-Adapter par type d'image
_IP_SCALE_PAR_TYPE = {
    "character":   IP_ADAPTER_SCALE,  # cohérence visage — scale normal
    "wide":        0.05,              # scène large — IP-Adapter quasi désactivé (évite le personnage)
    "environment": 0.01,              # paysage/objet — IP-Adapter totalement désactivé
}


# ===== REFINER =====

def _apply_refiner(latents, prompt_complet, negative_prompt, generator):
    """Passe Refiner SDXL — affine les 20% derniers steps à partir des latents Base."""
    import torch
    print("  ✨ Passe Refiner...")
    with torch.inference_mode():
        return _refiner(
            prompt=prompt_complet,
            negative_prompt=negative_prompt,
            image=latents,
            num_inference_steps=INFERENCE_STEPS,
            denoising_start=0.8,
            generator=generator,
        ).images[0]


# ===== FONCTIONS =====

def reset_ancre():
    """
    Réinitialise l'image ancre.
    À appeler avant chaque nouvelle vidéo.
    """
    global _image_ancre
    _image_ancre = None
    print("🔄 Image ancre réinitialisée")


_NEGATIVE_PAR_TYPE = {
    "character": (
        "blurry, lowres, bad anatomy, worst quality, low quality, "
        "watermark, text, logo, duplicate, cropped, out of frame, "
        "ugly, deformed, noisy, oversaturated, "
        "photorealistic, photography, photo, realistic, "
        "3d render, hyperrealistic, RAW photo"
    ),
    "wide": (
        "blurry, lowres, worst quality, low quality, "
        "watermark, text, logo, duplicate, cropped, "
        "ugly, deformed, noisy, oversaturated, "
        "photorealistic, photography, photo, realistic, "
        "3d render, hyperrealistic, RAW photo, "
        "close-up face, portrait, headshot"
    ),
    "environment": (
        "blurry, lowres, worst quality, low quality, "
        "watermark, text, logo, duplicate, cropped, "
        "ugly, deformed, noisy, oversaturated, "
        "photorealistic, photography, photo, realistic, "
        "3d render, hyperrealistic, RAW photo, "
        "person, people, human, man, woman, girl, boy, figure, character, face, portrait, body"
    ),
}


def generate_image(prompt, index, style="cinematic", seed=42, ip_scale_override=None, image_type="character"):
    """
    Génère une image pour un segment de la vidéo.

    Logique :
      - index 0  → image ancre, générée librement (IP-Adapter désactivé)
      - index > 0 → image conditionnée sur l'ancre via IP-Adapter

    Args:
        prompt     : description textuelle de la scène
        index      : position dans la séquence (0 = ancre)
        style      : style artistique global
        seed       : seed de génération
        image_type : "character" | "wide" | "environment" — adapte le negative prompt

    Returns:
        str : chemin vers l'image PNG sauvegardée (WIDTH_FINAL × HEIGHT_FINAL)
    """
    global _image_ancre

    if _pipe is None:
        raise RuntimeError("Modèle non chargé — appelle charger_modele() d'abord")

    prompt_complet = (
        f"{prompt}, {style}, "
        "painterly brushstrokes, visible texture, artistic, "
        "non-photorealistic, hand painted, "
        "highly detailed, masterpiece quality"
    )
    negative_prompt = _NEGATIVE_PAR_TYPE.get(image_type, _NEGATIVE_PAR_TYPE["character"])

    import torch
    # seed différente par image → compositions variées même avec IP-Adapter
    generator    = torch.Generator(device="cuda").manual_seed(seed + index)
    use_refiner  = AVEC_REFINER and _refiner is not None
    scale_conditionné = ip_scale_override if ip_scale_override is not None else IP_ADAPTER_SCALE

    base_kwargs = dict(
        negative_prompt=negative_prompt,
        num_inference_steps=INFERENCE_STEPS,
        guidance_scale=GUIDANCE_SCALE,
        width=WIDTH,
        height=HEIGHT,
        generator=generator,
    )
    if use_refiner:
        base_kwargs["output_type"]    = "latent"
        base_kwargs["denoising_end"]  = 0.8

    if index == 0 or _image_ancre is None:
        # ── IMAGE ANCRE : génération libre ────────────────────────────────
        print(f"  🎨 Image ancre (index {index}) — génération libre...")

        image_neutre = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        _pipe.set_ip_adapter_scale(0.01)

        with torch.inference_mode():
            result = _pipe(prompt=prompt_complet, ip_adapter_image=image_neutre, **base_kwargs)

        _pipe.set_ip_adapter_scale(IP_ADAPTER_SCALE)

        image = _apply_refiner(result.images, prompt_complet, negative_prompt, generator) \
                if use_refiner else result.images[0]
        _image_ancre = image

    else:
        # ── IMAGES SUIVANTES : conditionnées sur l'ancre ──────────────────
        print(f"  🔗 Image {index} — conditionnée (scale={scale_conditionné})...")
        _pipe.set_ip_adapter_scale(scale_conditionné)

        with torch.inference_mode():
            result = _pipe(prompt=prompt_complet, ip_adapter_image=_image_ancre, **base_kwargs)

        _pipe.set_ip_adapter_scale(IP_ADAPTER_SCALE)

        image = _apply_refiner(result.images, prompt_complet, negative_prompt, generator) \
                if use_refiner else result.images[0]

    # ── UPSCALE → résolution finale ────────────────────────────────────────
    image = _upscale_image(image)

    # ── SAUVEGARDE ─────────────────────────────────────────────────────────
    chemin = f"{DOSSIERS['images']}/image_{index}.png"
    image.save(chemin)
    print(f"  ✅ Sauvegardée : {chemin} ({WIDTH_FINAL}×{HEIGHT_FINAL})")
    return chemin


def generer_sequence_images(prompts, style="cinematic", image_types=None):
    """
    Génère toute une séquence d'images cohérentes pour une vidéo.
    Réinitialise automatiquement l'ancre au début.
    Génère une seed aléatoire unique par vidéo.

    Args:
        prompts     : list[str] — un prompt par phrase de l'histoire
        style       : style artistique global
        image_types : list[str] | None — type par image ("character" | "wide" | "environment")
                      Détermine le scale IP-Adapter dynamiquement.

    Returns:
        list[str] : chemins vers les images générées dans l'ordre
    """
    if _pipe is None:
        charger_modele()

    reset_ancre()

    seed = random.randint(0, 999999)

    from tqdm import tqdm

    print(f"🎬 Génération de {len(prompts)} images cohérentes...")
    print(f"   Style      : {style}")
    print(f"   IP-Scale   : {IP_ADAPTER_SCALE}")
    print(f"   Résolution : {WIDTH}×{HEIGHT} → {WIDTH_FINAL}×{HEIGHT_FINAL}")
    print(f"   Upscale    : {UPSCALE_METHOD}")
    print(f"   Refiner    : {'activé' if AVEC_REFINER else 'désactivé'}")
    print(f"   Seed       : {seed}")
    print("─────────────────────────────────────")

    chemins = []
    for i, prompt in enumerate(tqdm(prompts, desc="🎨 Images SDXL", unit="img")):
        img_type   = image_types[i] if image_types and i < len(image_types) else "character"
        ip_scale   = _IP_SCALE_PAR_TYPE.get(img_type, IP_ADAPTER_SCALE)
        tqdm.write(f"\n[{i+1}/{len(prompts)}] [{img_type}] scale={ip_scale}  {prompt[:60]}...")
        chemin = generate_image(prompt, index=i, style=style, seed=seed, ip_scale_override=ip_scale, image_type=img_type)
        chemins.append(chemin)

    print("\n✅ Séquence complète !")
    return chemins


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    from config import STYLE_IMAGE

    prompts_test = [
        "Napoleon Bonaparte in imperial uniform, intense gaze, bicorne hat, hands clasped behind back, candlelit war room",
        "Vast snowfield of the Battle of Austerlitz, thousands of soldiers clashing, smoke and chaos, dawn breaking over the horizon",
        "Weathered military map of Europe spread on a wooden table, quill pen, melted candle, red wax seal",
        "Napoleon standing alone on the rocky cliffs of Saint Helena island, stormy ocean below, grey sky, exile",
    ]

    types_test = ["character", "wide", "environment", "wide"]

    charger_modele()
    chemins = generer_sequence_images(prompts_test, style=STYLE_IMAGE, image_types=types_test)

    # Aperçu côte à côte
    APERCU_W, APERCU_H = 216, 384
    images = [Image.open(c).resize((APERCU_W, APERCU_H)) for c in chemins]
    bande  = Image.new("RGB", (APERCU_W * len(images) + 4 * (len(images) - 1), APERCU_H), (30, 30, 30))
    for i, img in enumerate(images):
        bande.paste(img, (i * (APERCU_W + 4), 0))
    bande.save("output/images/apercu_sequence.png")
    print("📸 Aperçu sauvegardé : output/images/apercu_sequence.png")