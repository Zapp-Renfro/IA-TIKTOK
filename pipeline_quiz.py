# ==========================================
# pipeline_quiz.py — Orchestrateur format Quiz/Reveal
# Format : Title Card (image thème) + N révélations avec titre centré
# Pas de voix — musique seule
# N'interfère pas avec pipeline.py (format narratif)
# ==========================================

import time
import random

from config import (
    DOSSIERS, init_dossiers,
    QUIZ_NB_ARMURES, QUIZ_TITLE_DUREE, QUIZ_ITEM_DUREE, QUIZ_STYLE_IMAGE,
    QUIZ_LANGUE, QUIZ_MOOD,
)
from modules.quiz_content import get_quiz_data, afficher_quiz_data
from modules.title_card   import creer_title_card
from modules.image        import charger_modele, generate_image, reset_ancre
from modules.video        import assembler_video_quiz


# ===== PIPELINE =====

def creer_quiz(theme=None, question_override=None):
    """
    Pipeline complet de génération d'une vidéo TikTok au format quiz/reveal.

    Structure de la vidéo générée :
        [Title Card 3.5s  — image IA du thème + question en surimpression]
        [Item 1 — image IA de l'item + titre centré]
        [Item 2 — ...]
        ...
        [Item N — ...]

    Pas de voix — musique seule.

    Args:
        theme             : thème optionnel (ex: "armures médiévales fantastiques")
                            si None, le LLM choisit librement
        question_override : remplace la question générée par le LLM

    Returns:
        str  : chemin vers la vidéo finale
        None : en cas d'erreur
    """
    debut = time.time()

    print("╔══════════════════════════════════════╗")
    print("║    IA-TIKTOK  —  FORMAT QUIZ         ║")
    print("╚══════════════════════════════════════╝")
    print(f"  Thème    : {theme or 'LLM choisit'}")
    print(f"  Langue   : {QUIZ_LANGUE}")
    print(f"  Items    : {QUIZ_NB_ARMURES} × {QUIZ_ITEM_DUREE}s")
    print("─────────────────────────────────────")

    init_dossiers()

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 1 — CONTENU QUIZ
    # ══════════════════════════════════════════════════════════════════════
    print("\n❓ ÉTAPE 1 — Génération du contenu quiz...")

    data = get_quiz_data(theme=theme, nb_armures=QUIZ_NB_ARMURES)
    if not data:
        print("❌ Échec génération contenu. Abandon.")
        return None

    if question_override:
        data["question"] = question_override

    question           = data["question"]
    mood               = data["mood"]
    theme_image_prompt = data["theme_image_prompt"]
    armures            = data["armures"]

    afficher_quiz_data(data)

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 2 — IMAGES SDXL
    # ══════════════════════════════════════════════════════════════════════
    print(f"\n🎨 ÉTAPE 2 — Génération des images ({len(armures) + 1} au total)...")
    print(f"   Style : {QUIZ_STYLE_IMAGE}")
    print(f"   Mode  : génération libre (reset ancre entre chaque image)")
    print("─────────────────────────────────────")

    charger_modele()

    # ── Image de couverture du thème (pour le title card) ──────────────────
    print("\n  [0] Image thème (couverture)")
    reset_ancre()
    theme_image_path = generate_image(
        prompt = theme_image_prompt,
        index  = 99,             # index hors séquence items (image_99.png)
        style  = QUIZ_STYLE_IMAGE,
        seed   = random.randint(0, 999999),
    )

    # ── Images des items (indépendantes — reset ancre entre chaque) ────────
    chemins_images = []
    for i, armure in enumerate(armures):
        print(f"\n  [{i+1}/{len(armures)}] {armure['nom']}")
        reset_ancre()
        chemin = generate_image(
            prompt = armure["image_prompt"],
            index  = i,
            style  = QUIZ_STYLE_IMAGE,
            seed   = random.randint(0, 999999),
        )
        chemins_images.append(chemin)

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 3 — TITLE CARD (image thème + question)
    # ══════════════════════════════════════════════════════════════════════
    print("\n🎬 ÉTAPE 3 — Génération du title card...")

    title_clip = creer_title_card(
        question   = question,
        duree      = QUIZ_TITLE_DUREE,
        image_path = theme_image_path,
    )

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 4 — ASSEMBLAGE VIDÉO
    # ══════════════════════════════════════════════════════════════════════
    print("\n🎬 ÉTAPE 4 — Assemblage vidéo...")

    noms_armures = [a["nom"] for a in armures]

    video_finale = assembler_video_quiz(
        title_clip     = title_clip,
        chemins_images = chemins_images,
        noms_armures   = noms_armures,
        mood           = mood,
    )

    # ── Résumé ──────────────────────────────────────────────────────────────
    duree_pipeline = round(time.time() - debut, 1)
    minutes  = int(duree_pipeline // 60)
    secondes = int(duree_pipeline % 60)

    print("\n╔══════════════════════════════════════╗")
    print("║              ✨ TERMINÉ !             ║")
    print("╚══════════════════════════════════════╝")
    print(f"  Question  : {question}")
    print(f"  Mood      : {mood}")
    print(f"  Durée     : {minutes}m {secondes}s")
    print(f"  Fichier   : {video_finale}")
    print("─────────────────────────────────────")

    return video_finale


# ===== LANCEMENT =====
if __name__ == "__main__":
    # Exemple : thème libre (LLM choisit)
    creer_quiz()

    # Exemple : thème imposé
    # creer_quiz(theme="armures médiévales fantastiques")

    # Exemple : question imposée, thème libre
    # creer_quiz(question_override="Si tu connais ton homme, quelle armure il choisit ?")
