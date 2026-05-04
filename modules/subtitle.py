# ==========================================
# modules/subtitle.py — Rendu sous-titres
# Style TikTok viral :
#   - MAJUSCULES
#   - contour épais
#   - mot actif scalé (20% plus grand) en jaune
#   - fond semi-transparent derrière le bloc texte
#   - Ken Burns par segment (zoom_in | zoom_out | pan_right | pan_left)
# ==========================================

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, concatenate_videoclips
from tqdm import tqdm
from config import SOUS_TITRES, WIDTH_FINAL, HEIGHT_FINAL, FPS, ZOOM_MAX

# ===== CONSTANTES ANIMATION =====
FONDU_FRAMES    = 6
COULEUR_ACTIF   = (255, 220, 0)
COULEUR_PASSE   = (255, 255, 255)
COULEUR_CONTOUR = (0, 0, 0)

# Cache image : évite de relire le disque à chaque frame
_image_cache = {}


def vider_cache():
    """Vide le cache image entre deux vidéos (mode batch)."""
    _image_cache.clear()


# ===== FONCTIONS INTERNES =====

def _charger_police(taille):
    candidats = [SOUS_TITRES["police"], r"C:\Windows\Fonts\arialbd.ttf"]
    for chemin in candidats:
        try:
            return ImageFont.truetype(chemin, taille)
        except Exception:
            continue
    print("⚠️ Aucune police trouvée, fallback sur police par défaut")
    return ImageFont.load_default()


def _wrap_mots(mots, max_mots):
    lignes = []
    for i in range(0, len(mots), max_mots):
        lignes.append(mots[i:i + max_mots])
    return lignes


def _dessiner_mot(draw, mot, x, y, font, couleur, epaisseur, alpha=255):
    def blend(c):
        return tuple(int(c_i * alpha / 255) for c_i in c)

    couleur_blend = blend(couleur)
    # Drop shadow : offset diagonal bas-droite, semi-transparent
    shadow_alpha  = int(alpha * 0.55)
    shadow_color  = tuple(int(c * shadow_alpha / 255) for c in COULEUR_CONTOUR)
    offset        = max(epaisseur, 2)
    draw.text((x + offset, y + offset), mot, font=font, fill=shadow_color)
    draw.text((x, y), mot, font=font, fill=couleur_blend)


def _ouvrir_image(image_path):
    """Charge l'image de fond et la met en cache (une seule lecture disque par segment)."""
    if image_path not in _image_cache:
        img = Image.open(image_path).resize((WIDTH_FINAL, HEIGHT_FINAL), Image.LANCZOS)
        _image_cache[image_path] = img
    return _image_cache[image_path].copy()


def _transform_ken_burns(img, progress, kb_type):
    """
    Applique un effet Ken Burns à l'image PIL.

    Args:
        img      : Image PIL (WIDTH_FINAL × HEIGHT_FINAL)
        progress : float 0.0 → 1.0 (position dans le segment)
        kb_type  : 'zoom_in' | 'zoom_out' | 'pan_right' | 'pan_left'

    Returns:
        Image PIL recadrée à WIDTH_FINAL × HEIGHT_FINAL
    """
    # Smoothstep : ease-in-out cubique — le mouvement démarre doucement,
    # accélère, puis freine (vs linéaire qui paraît mécanique)
    p = progress * progress * (3 - 2 * progress)

    zoom = ZOOM_MAX  # ex: 1.08

    if kb_type == "zoom_in":
        scale = 1.0 + (zoom - 1.0) * p
    elif kb_type == "zoom_out":
        scale = zoom - (zoom - 1.0) * p
    elif kb_type in ("pan_right", "pan_left"):
        scale = zoom
    else:
        return img

    new_w = int(WIDTH_FINAL  * scale)
    new_h = int(HEIGHT_FINAL * scale)
    # BILINEAR : 3× plus rapide que LANCZOS, imperceptible à 1/30s par frame
    img_scaled = img.resize((new_w, new_h), Image.BILINEAR)

    margin_x = (new_w - WIDTH_FINAL)  // 2
    margin_y = (new_h - HEIGHT_FINAL) // 2

    if kb_type == "pan_right":
        # la fenêtre de crop glisse vers la droite
        left = int(margin_x * p * 2)
        left = max(0, min(left, new_w - WIDTH_FINAL))
    elif kb_type == "pan_left":
        # la fenêtre de crop glisse vers la gauche
        left = int(margin_x * 2 * (1.0 - p))
        left = max(0, min(left, new_w - WIDTH_FINAL))
    else:
        left = margin_x

    top = margin_y
    return img_scaled.crop((left, top, left + WIDTH_FINAL, top + HEIGHT_FINAL))


def _creer_frame_karaoke(image_path, mots_passes, mot_actif, alpha_actif,
                          font, font_actif, pos_y, progress=0.0, ken_burns="zoom_in",
                          bg_pil=None):
    """
    Crée une frame PIL avec :
    - effet Ken Burns appliqué à l'image de fond (ou bg_pil si fourni)
    - fond semi-transparent derrière le bloc texte
    - mots précédents en blanc (police normale)
    - mot actuel : boîte jaune surlignée + texte sombre (style TikTok viral)

    bg_pil : PIL.Image | None — si fourni, utilisé directement comme fond (pas de Ken Burns)
    """
    epaisseur        = SOUS_TITRES["epaisseur_contour"]
    max_mots         = SOUS_TITRES["max_mots_par_ligne"]
    fond_alpha       = SOUS_TITRES.get("fond_alpha", 0)
    fond_actif_alpha = SOUS_TITRES.get("fond_actif_alpha", 0)
    couleur_fond_act = SOUS_TITRES.get("couleur_fond_actif", (255, 220, 0))
    pad              = 24

    tous_mots        = mots_passes + ([mot_actif] if mot_actif else [])
    lignes           = _wrap_mots(tous_mots, max_mots)
    idx_actif_global = len(mots_passes)

    MAX_LIGNES = 3
    if len(lignes) > MAX_LIGNES:
        # Recalcule l'index actif après suppression des lignes du haut
        mots_supprimes = sum(len(lignes[i]) for i in range(len(lignes) - MAX_LIGNES))
        lignes = lignes[-MAX_LIGNES:]
        idx_actif_global = max(0, idx_actif_global - mots_supprimes)

    # ── Helpers layout ──────────────────────────────────────────────────────

    def debut_ligne(l_idx):
        return sum(len(lignes[i]) for i in range(l_idx))

    def font_du_mot(idx_global):
        return font_actif if (mot_actif and idx_global == idx_actif_global) else font

    def hauteur_ligne(l_idx):
        debut = debut_ligne(l_idx)
        fin   = debut + len(lignes[l_idx])
        if mot_actif and debut <= idx_actif_global < fin:
            return font_actif.getbbox("A")[3] + 12
        return font.getbbox("A")[3] + 12

    def largeur_ligne(l_idx):
        debut = debut_ligne(l_idx)
        return sum(
            font_du_mot(debut + m_idx).getbbox(m + " ")[2]
            for m_idx, m in enumerate(lignes[l_idx])
        )

    total_h  = sum(hauteur_ligne(i) for i in range(len(lignes)))
    max_larg = max(largeur_ligne(i) for i in range(len(lignes)))

    # ── Image de fond + Ken Burns ───────────────────────────────────────────
    if bg_pil is not None:
        img = bg_pil.copy()
    else:
        img = _ouvrir_image(image_path)
        img = _transform_ken_burns(img, progress, ken_burns)

    # ── Overlays : fond global + boîte mot actif ────────────────────────────
    need_overlay = fond_alpha > 0 or (fond_actif_alpha > 0 and mot_actif)
    if need_overlay:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ov_draw = ImageDraw.Draw(overlay)

        if fond_alpha > 0:
            rx1 = (WIDTH_FINAL - max_larg) // 2 - pad
            ry1 = pos_y - pad
            rx2 = (WIDTH_FINAL + max_larg) // 2 + pad
            ry2 = pos_y + total_h + pad
            ov_draw.rounded_rectangle([rx1, ry1, rx2, ry2], radius=18, fill=(0, 0, 0, fond_alpha))

        if fond_actif_alpha > 0 and mot_actif:
            # Recherche la position exacte du mot actif pour dessiner la boîte
            y_cur = pos_y
            found = False
            for l_idx, ligne in enumerate(lignes):
                if found:
                    break
                debut   = debut_ligne(l_idx)
                h_ligne = hauteur_ligne(l_idx)
                larg    = largeur_ligne(l_idx)
                x       = (WIDTH_FINAL - larg) // 2
                for m_idx, mot in enumerate(ligne):
                    idx_global = debut + m_idx
                    f_mot      = font_du_mot(idx_global)
                    h_mot      = f_mot.getbbox("A")[3]
                    y_mot      = y_cur + (h_ligne - h_mot) // 2
                    if idx_global == idx_actif_global:
                        mot_w     = f_mot.getbbox(mot)[2]
                        ph, pv    = 12, 6
                        alpha_box = int(fond_actif_alpha * alpha_actif / 255)
                        ov_draw.rounded_rectangle(
                            [x - ph, y_mot - pv, x + mot_w + ph, y_mot + h_mot + pv],
                            radius=10,
                            fill=(*couleur_fond_act, alpha_box)
                        )
                        found = True
                        break
                    x += f_mot.getbbox(mot + " ")[2]
                y_cur += h_ligne

        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    draw = ImageDraw.Draw(img)

    # ── Rendu des mots ───────────────────────────────────────────────────────
    y_cursor = pos_y
    for l_idx, ligne in enumerate(lignes):
        debut   = debut_ligne(l_idx)
        h_ligne = hauteur_ligne(l_idx)
        larg    = largeur_ligne(l_idx)
        x       = (WIDTH_FINAL - larg) // 2

        for m_idx, mot in enumerate(ligne):
            idx_global = debut + m_idx
            est_actif  = mot_actif and (idx_global == idx_actif_global)
            f_mot      = font_actif if est_actif else font
            alpha      = alpha_actif if est_actif else 255

            if est_actif and fond_actif_alpha > 0:
                # Texte sombre sur boîte jaune — pas de contour pour ne pas brouiller
                couleur    = (20, 20, 20)
                ep_mot     = 0
            elif est_actif:
                couleur    = COULEUR_ACTIF
                ep_mot     = epaisseur
            else:
                couleur    = COULEUR_PASSE
                ep_mot     = epaisseur

            h_mot = f_mot.getbbox("A")[3]
            y_mot = y_cursor + (h_ligne - h_mot) // 2

            _dessiner_mot(draw, mot, x, y_mot, f_mot, couleur, ep_mot, alpha)
            x += f_mot.getbbox(mot + " ")[2]

        y_cursor += h_ligne

    return np.array(img)


# ===== FONCTION PRINCIPALE =====

def creer_segment_sous_titres(image_path, phrase, duree_totale, ken_burns="zoom_in", word_timestamps=None):
    """
    Crée un clip vidéo d'une phrase avec animation TikTok viral + Ken Burns.

    Corrections v2 :
    - Durée par mot proportionnelle au nombre de caractères (sync audio)
    - Chaque frame générée individuellement → Ken Burns parfaitement fluide
    - Resize BILINEAR sur frames intermédiaires (plus rapide que LANCZOS)

    Args:
        image_path   : chemin vers l'image de fond
        phrase       : phrase complète à afficher
        duree_totale : durée totale du segment en secondes
        ken_burns    : type d'effet Ken Burns pour ce segment

    Returns:
        VideoClip : clip MoviePy avec sous-titres animés
    """
    taille     = SOUS_TITRES["taille_police"]
    scale      = SOUS_TITRES.get("scale_actif", 1.2)
    majuscules = SOUS_TITRES.get("majuscules", True)

    font       = _charger_police(taille)
    font_actif = _charger_police(int(taille * scale))

    mots = phrase.split()
    if majuscules:
        mots = [m.upper() for m in mots]

    nb_mots     = len(mots)
    pos_y       = int(HEIGHT_FINAL * SOUS_TITRES["position_y"])
    total_frames = int(duree_totale * FPS)

    # ── Durée par mot : timestamps réels (stable-ts) ou fallback caractères ──
    frames_par_mot = []
    frames_alloues = 0

    wt_valides = (
        word_timestamps is not None
        and len(word_timestamps) == nb_mots
    )

    if wt_valides:
        # Timestamps mot par mot fournis par stable-ts — sync exacte
        for i in range(nb_mots):
            if i < nb_mots - 1:
                debut_cur  = word_timestamps[i]["start"]
                debut_next = word_timestamps[i + 1]["start"]
                f = max(int((debut_next - debut_cur) * FPS), FONDU_FRAMES + 1)
                frames_par_mot.append(f)
                frames_alloues += f
            else:
                frames_par_mot.append(max(total_frames - frames_alloues, FONDU_FRAMES + 1))
    else:
        # Fallback : proportionnel au nombre de caractères
        total_chars = sum(max(len(m), 1) for m in mots)
        for i, m in enumerate(mots):
            if i < nb_mots - 1:
                f = max(int(total_frames * max(len(m), 1) / total_chars), FONDU_FRAMES + 1)
                frames_par_mot.append(f)
                frames_alloues += f
            else:
                frames_par_mot.append(max(total_frames - frames_alloues, FONDU_FRAMES + 1))

    nb_frames_total = sum(frames_par_mot)
    frame_global    = 0
    clips           = []

    pbar = tqdm(total=nb_frames_total, desc="  🖼️  frames", unit="fr", leave=False, ncols=80)
    try:
        for j in range(nb_mots):
            mots_passes = mots[:j]
            mot_actif   = mots[j]
            fpm         = frames_par_mot[j]

            # ── Fondu d'apparition ─────────────────────────────────────────────
            nb_fondu = min(FONDU_FRAMES, fpm)
            for f in range(nb_fondu):
                progress = frame_global / max(nb_frames_total - 1, 1)
                alpha    = int(255 * (f + 1) / FONDU_FRAMES)
                frame    = _creer_frame_karaoke(
                    image_path, mots_passes, mot_actif, alpha,
                    font, font_actif, pos_y, progress, ken_burns
                )
                clips.append(ImageClip(frame).with_duration(1 / FPS))
                frame_global += 1
                pbar.update(1)

            # ── Frames statiques — TOUTES générées individuellement ───────────
            # (suppression du "une seule image prolongée" qui figeait le zoom)
            for _ in range(fpm - nb_fondu):
                progress = frame_global / max(nb_frames_total - 1, 1)
                frame    = _creer_frame_karaoke(
                    image_path, mots_passes, mot_actif, 255,
                    font, font_actif, pos_y, progress, ken_burns
                )
                clips.append(ImageClip(frame).with_duration(1 / FPS))
                frame_global += 1
                pbar.update(1)
    finally:
        pbar.close()
        _image_cache.pop(image_path, None)

    return concatenate_videoclips(clips, method="compose")


def _charger_police_titre(taille):
    """
    Charge la police médiévale configurée.
    Cherche dans l'ordre : QUIZ_TITRE_POLICE, puis fallbacks Windows.
    """
    from config import QUIZ_TITRE_POLICE
    candidats = [
        QUIZ_TITRE_POLICE,
        r"C:\Windows\Fonts\palai.ttf",      # Palatino Linotype Italic
        r"C:\Windows\Fonts\garamond.ttf",   # Garamond
        r"C:\Windows\Fonts\georgia.ttf",    # Georgia (le plus lisible en fallback)
        r"C:\Windows\Fonts\arialbd.ttf",
    ]
    for chemin in candidats:
        try:
            return ImageFont.truetype(chemin, taille)
        except Exception:
            continue
    return ImageFont.load_default()


def creer_segment_titre(image_path, titre, duree, ken_burns="zoom_in"):
    """
    Crée un clip vidéo avec le titre de l'item affiché sur l'image.
    Style : calligraphie médiévale, taille modérée, sans contour,
    fond semi-transparent discret derrière le texte.
    Pas d'animation karaoke — le titre entier apparaît dès la première frame.

    Args:
        image_path : chemin vers l'image de fond
        titre      : texte du titre à afficher (nom de l'item)
        duree      : durée totale du segment en secondes
        ken_burns  : type d'effet Ken Burns

    Returns:
        VideoClip : clip MoviePy silencieux
    """
    from config import QUIZ_TITRE_TAILLE

    taille     = QUIZ_TITRE_TAILLE
    fond_alpha = 120    # fond discret derrière le texte
    font       = _charger_police_titre(taille)

    # Casse mixte (pas de MAJUSCULES) — plus élégant en calligraphie médiévale
    texte  = titre.title()
    mots   = texte.split()
    lignes = []
    for i in range(0, len(mots), 3):
        lignes.append(" ".join(mots[i:i + 3]))

    total_frames = int(duree * FPS)
    clips        = []

    try:
        for frame_idx in range(total_frames):
            progress = frame_idx / max(total_frames - 1, 1)
            img      = _ouvrir_image(image_path)
            img      = _transform_ken_burns(img, progress, ken_burns)

            h_ligne  = font.getbbox("A")[3] + 14
            total_h  = len(lignes) * h_ligne
            max_larg = max(font.getbbox(l)[2] for l in lignes)

            pos_y = int(HEIGHT_FINAL * 0.62)
            pad   = 22

            # ── Fond semi-transparent arrondi ────────────────────────────────────
            if fond_alpha > 0:
                rx1 = (WIDTH_FINAL - max_larg) // 2 - pad
                ry1 = pos_y - pad
                rx2 = (WIDTH_FINAL + max_larg) // 2 + pad
                ry2 = pos_y + total_h + pad

                overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                ov_draw = ImageDraw.Draw(overlay)
                ov_draw.rounded_rectangle(
                    [rx1, ry1, rx2, ry2],
                    radius=16,
                    fill=(0, 0, 0, fond_alpha)
                )
                img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

            draw  = ImageDraw.Draw(img)
            y_cur = pos_y

            for ligne in lignes:
                w = font.getbbox(ligne)[2]
                x = (WIDTH_FINAL - w) // 2
                # Texte ivoire — plus élégant que blanc pur sur fond sombre
                draw.text((x, y_cur), ligne, font=font, fill=(245, 235, 210))
                y_cur += h_ligne

            clips.append(ImageClip(np.array(img)).with_duration(1 / FPS))
    finally:
        _image_cache.pop(image_path, None)

    return concatenate_videoclips(clips, method="compose")


def creer_segment_sous_titres_clip(clip_path, phrase, duree_totale, word_timestamps=None):
    """
    Overlay sous-titres TikTok viral sur un clip vidéo existant.
    Pas de Ken Burns : le clip a déjà son propre mouvement.

    Args:
        clip_path      : chemin vers le clip .mp4 source (1080×1920)
        phrase         : phrase à afficher en sous-titre
        duree_totale   : durée cible du segment en secondes
        word_timestamps: list[dict] | None — timestamps mot par mot (stable-ts)

    Returns:
        VideoClip : clip MoviePy avec sous-titres animés
    """
    from moviepy import VideoFileClip

    taille     = SOUS_TITRES["taille_police"]
    scale      = SOUS_TITRES.get("scale_actif", 1.2)
    majuscules = SOUS_TITRES.get("majuscules", True)

    font       = _charger_police(taille)
    font_actif = _charger_police(int(taille * scale))

    mots = phrase.split()
    if majuscules:
        mots = [m.upper() for m in mots]

    nb_mots      = len(mots)
    pos_y        = int(HEIGHT_FINAL * SOUS_TITRES["position_y"])
    total_frames = int(duree_totale * FPS)

    # Durée par mot — même logique que creer_segment_sous_titres
    frames_par_mot = []
    frames_alloues = 0
    wt_valides     = word_timestamps is not None and len(word_timestamps) == nb_mots

    if wt_valides:
        for i in range(nb_mots):
            if i < nb_mots - 1:
                debut_cur  = word_timestamps[i]["start"]
                debut_next = word_timestamps[i + 1]["start"]
                f = max(int((debut_next - debut_cur) * FPS), FONDU_FRAMES + 1)
                frames_par_mot.append(f)
                frames_alloues += f
            else:
                frames_par_mot.append(max(total_frames - frames_alloues, FONDU_FRAMES + 1))
    else:
        total_chars = sum(max(len(m), 1) for m in mots)
        for i, m in enumerate(mots):
            if i < nb_mots - 1:
                f = max(int(total_frames * max(len(m), 1) / total_chars), FONDU_FRAMES + 1)
                frames_par_mot.append(f)
                frames_alloues += f
            else:
                frames_par_mot.append(max(total_frames - frames_alloues, FONDU_FRAMES + 1))

    nb_frames_total = sum(frames_par_mot)

    # Charge le clip source et normalise sa durée
    video_src      = VideoFileClip(clip_path)
    clip_duration  = video_src.duration
    frame_global   = 0
    clips          = []

    pbar = tqdm(total=nb_frames_total, desc="  🎞️  frames", unit="fr", leave=False, ncols=80)

    for j in range(nb_mots):
        mots_passes = mots[:j]
        mot_actif   = mots[j]
        fpm         = frames_par_mot[j]

        nb_fondu = min(FONDU_FRAMES, fpm)

        for f in range(nb_fondu):
            t      = min(frame_global / FPS, clip_duration - 1 / FPS)
            bg_pil = Image.fromarray(video_src.get_frame(t).astype(np.uint8))
            alpha  = int(255 * (f + 1) / FONDU_FRAMES)
            frame  = _creer_frame_karaoke(
                None, mots_passes, mot_actif, alpha,
                font, font_actif, pos_y, bg_pil=bg_pil
            )
            clips.append(ImageClip(frame).with_duration(1 / FPS))
            frame_global += 1
            pbar.update(1)

        for _ in range(fpm - nb_fondu):
            t      = min(frame_global / FPS, clip_duration - 1 / FPS)
            bg_pil = Image.fromarray(video_src.get_frame(t).astype(np.uint8))
            frame  = _creer_frame_karaoke(
                None, mots_passes, mot_actif, 255,
                font, font_actif, pos_y, bg_pil=bg_pil
            )
            clips.append(ImageClip(frame).with_duration(1 / FPS))
            frame_global += 1
            pbar.update(1)

    pbar.close()
    video_src.close()
    return concatenate_videoclips(clips, method="compose")


def creer_video_sous_titres(chemins_images, histoire, duree_par_phrase, ken_burns_types=None):
    """
    Crée la vidéo complète avec sous-titres pour toutes les phrases.

    Args:
        chemins_images   : list[str] — chemins vers les images
        histoire         : list[str] — phrases de l'histoire
        duree_par_phrase : float     — durée de chaque segment en secondes
        ken_burns_types  : list[str] | None — un type par segment (cycle si None)

    Returns:
        VideoClip : vidéo complète sans audio
    """
    from config import KEN_BURNS_SEQUENCE

    print(f"🎬 Création des segments sous-titrés ({len(histoire)} phrases)...")
    segments = []

    for i, (chemin_img, phrase) in enumerate(zip(chemins_images, histoire)):
        kb = ken_burns_types[i] if ken_burns_types else KEN_BURNS_SEQUENCE[i % len(KEN_BURNS_SEQUENCE)]
        print(f"  [{i+1}/{len(histoire)}] {phrase[:50]}...  [{kb}]")
        segment = creer_segment_sous_titres(chemin_img, phrase, duree_par_phrase, ken_burns=kb)
        segments.append(segment)

    print("✅ Segments sous-titrés créés !")
    return concatenate_videoclips(segments, method="compose")


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    import os
    from config import DOSSIERS, KEN_BURNS_SEQUENCE

    image_test = f"{DOSSIERS['images']}/image_0.png"

    if not os.path.exists(image_test):
        print(f"❌ Image test non trouvée : {image_test}")
        print("👉 Lance d'abord modules/image.py pour générer des images")
    else:
        phrase_test = "That's the story of a soldier who came back home after the war"
        duree_test  = 5.0
        kb_test     = KEN_BURNS_SEQUENCE[0]
        output_test = f"{DOSSIERS['video']}/test_sous_titres.mp4"

        print("🧪 Test sous-titres TikTok viral + Ken Burns")
        print(f"   Phrase     : {phrase_test}")
        print(f"   Durée      : {duree_test}s")
        print(f"   Ken Burns  : {kb_test}")
        print("─────────────────────────────────────")

        clip = creer_segment_sous_titres(image_test, phrase_test, duree_test, ken_burns=kb_test)
        clip.write_videofile(output_test, fps=FPS, codec="libx264", audio=False)
        print(f"✅ Vidéo test sauvegardée : {output_test}")
