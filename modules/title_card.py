# ==========================================
# modules/title_card.py — Génération du title card
# Texte centré sur fond sombre avec léger zoom Ken Burns
# Utilisé par le format quiz
# ==========================================

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, concatenate_videoclips
from config import WIDTH_FINAL, HEIGHT_FINAL, FPS, QUIZ_TITLE_DUREE, QUIZ_FOND_COULEUR


# ===== FONCTIONS INTERNES =====

def _charger_police_title(taille):
    """Essaie BebasNeue (projet), puis Arial Bold, puis fallback."""
    for chemin in ["BebasNeue-Regular.ttf", r"C:\Windows\Fonts\arialbd.ttf"]:
        try:
            return ImageFont.truetype(chemin, taille)
        except Exception:
            continue
    print("⚠️ Police titre non trouvée, fallback sur police par défaut")
    return ImageFont.load_default()


def _wrap_text(texte, font, max_largeur):
    """
    Découpe le texte en lignes qui rentrent dans max_largeur.
    Utilise les métriques de la police pour calculer les largeurs.
    """
    mots   = texte.split()
    lignes = []
    ligne  = ""

    for mot in mots:
        test = (ligne + " " + mot).strip()
        w    = font.getbbox(test)[2]
        if w <= max_largeur:
            ligne = test
        else:
            if ligne:
                lignes.append(ligne)
            ligne = mot

    if ligne:
        lignes.append(ligne)

    return lignes


def _creer_fond_sombre(couleur_base):
    """
    Génère un fond sombre avec dégradé de vignette via numpy.
    Plus rapide que de dessiner des rectangles frame par frame.
    """
    fond = np.zeros((HEIGHT_FINAL, WIDTH_FINAL, 3), dtype=np.float32)

    # Remplissage couleur de base
    fond[:, :] = couleur_base

    # Vignette : assombrit les bords, légèrement plus clair au centre
    for y in range(HEIGHT_FINAL):
        for_y = 1.0 - 0.45 * (abs(2.0 * y / HEIGHT_FINAL - 1.0) ** 1.5)
        fond[y] = fond[y] * for_y

    # Vignette horizontale (plus légère)
    for x in range(WIDTH_FINAL):
        for_x = 1.0 - 0.25 * (abs(2.0 * x / WIDTH_FINAL - 1.0) ** 2.0)
        fond[:, x] = fond[:, x] * for_x

    return np.clip(fond, 0, 255).astype(np.uint8)


def creer_frame_title(question, progress=0.0, image_fond=None):
    """
    Génère une frame PIL pour le title card.

    Args:
        question   : texte de la question à afficher
        progress   : float 0.0 → 1.0 (position dans le clip, pour le léger zoom)
        image_fond : np.array RGB optionnel — image de fond SDXL.
                     Si None, utilise le fond sombre généré par PIL.

    Returns:
        np.array RGB (HEIGHT_FINAL × WIDTH_FINAL × 3)
    """
    # ── Fond : image SDXL ou fond sombre PIL ────────────────────────────────
    if image_fond is not None:
        # Assombrit l'image pour rendre le texte lisible
        img_fond = Image.fromarray(image_fond)
        img_fond = img_fond.resize((WIDTH_FINAL, HEIGHT_FINAL), Image.BILINEAR)
        arr = np.array(img_fond, dtype=np.float32)
        # Vignette + assombrissement global (facteur 0.45)
        for y in range(HEIGHT_FINAL):
            fy = 1.0 - 0.35 * (abs(2.0 * y / HEIGHT_FINAL - 1.0) ** 1.5)
            arr[y] = arr[y] * 0.45 * fy
        fond_array = np.clip(arr, 0, 255).astype(np.uint8)
    else:
        fond_array = _creer_fond_sombre(QUIZ_FOND_COULEUR)
    img        = Image.fromarray(fond_array)
    draw       = ImageDraw.Draw(img)

    # ── Séparateurs dorés ────────────────────────────────────────────────────
    couleur_or = (190, 150, 70)
    sep_w      = int(WIDTH_FINAL * 0.55)
    sep_x      = (WIDTH_FINAL - sep_w) // 2
    centre_y   = HEIGHT_FINAL // 2

    draw.line([(sep_x, centre_y - 80), (sep_x + sep_w, centre_y - 80)],
              fill=couleur_or, width=2)
    draw.line([(sep_x, centre_y + 80), (sep_x + sep_w, centre_y + 80)],
              fill=couleur_or, width=2)

    # Petits losanges aux extrémités des séparateurs
    for sx in [sep_x, sep_x + sep_w]:
        for sy in [centre_y - 80, centre_y + 80]:
            draw.polygon(
                [(sx-6, sy), (sx, sy-6), (sx+6, sy), (sx, sy+6)],
                fill=couleur_or
            )

    # ── Texte question ───────────────────────────────────────────────────────
    taille   = 88
    marge    = 90
    font     = _charger_police_title(taille)
    max_larg = WIDTH_FINAL - marge * 2
    lignes   = _wrap_text(question.upper(), font, max_larg)

    h_ligne  = font.getbbox("A")[3] + 18
    total_h  = len(lignes) * h_ligne
    y_start  = (HEIGHT_FINAL - total_h) // 2

    epaisseur_contour = 4

    for i, ligne in enumerate(lignes):
        w = font.getbbox(ligne)[2]
        x = (WIDTH_FINAL - w) // 2
        y = y_start + i * h_ligne

        # Contour noir
        for dx, dy in [
            (-epaisseur_contour, 0), (epaisseur_contour, 0),
            (0, -epaisseur_contour), (0, epaisseur_contour),
            (-epaisseur_contour, -epaisseur_contour),
            (epaisseur_contour,  epaisseur_contour),
            (-epaisseur_contour,  epaisseur_contour),
            (epaisseur_contour, -epaisseur_contour),
        ]:
            draw.text((x + dx, y + dy), ligne, font=font, fill=(0, 0, 0))

        # Texte blanc
        draw.text((x, y), ligne, font=font, fill=(255, 255, 255))

    # ── Léger zoom Ken Burns (3% max — très subtil sur un titre) ────────────
    if progress > 0:
        zoom  = 1.0 + 0.03 * progress
        new_w = int(WIDTH_FINAL  * zoom)
        new_h = int(HEIGHT_FINAL * zoom)
        img   = img.resize((new_w, new_h), Image.BILINEAR)
        mx    = (new_w - WIDTH_FINAL)  // 2
        my    = (new_h - HEIGHT_FINAL) // 2
        img   = img.crop((mx, my, mx + WIDTH_FINAL, my + HEIGHT_FINAL))

    return np.array(img)


# ===== FONCTION PRINCIPALE =====

def creer_title_card(question, duree=QUIZ_TITLE_DUREE, image_path=None):
    """
    Crée un clip MoviePy pour le title card.

    Args:
        question   : texte de la question à afficher
        duree      : durée du clip en secondes
        image_path : chemin optionnel vers une image de fond SDXL (1080×1920).
                     Si None, utilise le fond sombre PIL.

    Returns:
        VideoClip : clip silencieux prêt à être assemblé
    """
    image_fond = None
    if image_path:
        try:
            img_pil    = Image.open(image_path).resize((WIDTH_FINAL, HEIGHT_FINAL), Image.BILINEAR)
            image_fond = np.array(img_pil.convert("RGB"))
        except Exception as e:
            print(f"⚠️ Impossible de charger l'image de fond ({e}) — fallback fond sombre")

    nb_frames = int(duree * FPS)
    clips     = []

    for i in range(nb_frames):
        progress = i / max(nb_frames - 1, 1)
        frame    = creer_frame_title(question, progress=progress, image_fond=image_fond)
        clips.append(ImageClip(frame).with_duration(1 / FPS))

    clip = concatenate_videoclips(clips, method="compose")
    print(f"✅ Title card généré ({duree}s — \"{question[:40]}...\")")
    return clip


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    import os
    from config import DOSSIERS

    os.makedirs(DOSSIERS["video"], exist_ok=True)

    question_test = "Si tu connais ton homme, quelle armure il choisit ?"
    output_test   = f"{DOSSIERS['video']}/test_title_card.mp4"

    print("🧪 Test title card")
    print(f"   Question : {question_test}")
    print("─────────────────────────────────────")

    clip = creer_title_card(question_test)
    clip.write_videofile(output_test, fps=FPS, codec="libx264", audio=False)
    print(f"✅ Sauvegardé : {output_test}")
