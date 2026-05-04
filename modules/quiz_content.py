# ==========================================
# modules/quiz_content.py — Génération contenu quiz
# Format : question (title card) + N items à révéler
# Utilise Ollama (llama3) en local
# ==========================================

import json
import re
import ollama
from config import MODELE_LLM, MOODS_DISPONIBLES, QUIZ_NB_ARMURES, QUIZ_LANGUE


def get_quiz_data(theme=None, nb_armures=QUIZ_NB_ARMURES):
    """
    Génère le contenu d'un quiz TikTok via Ollama.

    Args:
        theme     : thème optionnel (ex: "armures médiévales", "épées légendaires")
                    si None, le LLM choisit librement
        nb_armures: nombre d'items à révéler (défaut : QUIZ_NB_ARMURES)

    Returns:
        dict :
            question    : str         — texte du title card
            mood        : str         — parmi MOODS_DISPONIBLES
            armures     : list[dict]  — chaque dict contient nom, description, image_prompt
        ou None en cas d'erreur
    """
    moods_str  = " | ".join(MOODS_DISPONIBLES)
    langue     = QUIZ_LANGUE

    theme_part = (
        f"Theme: {theme}"
        if theme else
        "Choose an engaging theme (medieval armors, legendary weapons, mythological warriors, "
        "magical artifacts, historical battle gear, fantasy creatures...)"
    )

    prompt = f"""
You are a creative director making viral TikTok quiz videos.

{theme_part}
Language for all text output: {langue}

Create a TikTok quiz reveal video with:
- A short provocative question for the title card (the hook that makes people watch)
- Exactly {nb_armures} items to reveal one by one
- A cover image prompt for the title card that visually represents the theme

Rules for the question:
- Short and punchy (<70 characters), written in {langue}
- Must trigger curiosity or self-identification ("which one are you?", "do you know your man?")
- Example: "Si tu connais ton homme, quelle armure il choisit ?"

Rules for the cover image (theme_image_prompt):
- A dramatic scene or composition representing the overall theme IN ENGLISH
- Must evoke the mood and category (e.g. for medieval armors: a grand hall with display armor, torchlight, stone walls)
- No specific item, no humans — atmospheric wide establishing shot
- dark dramatic lighting, highly detailed, cinematic composition

Rules for each item:
- nom: the item name in {langue}, short (2-5 words)
- description: ONE evocative sentence in {langue}, spoken by a narrator
  (atmospheric, poetic, makes the viewer feel something)
- image_prompt: detailed visual description IN ENGLISH for AI image generation
  CRITICAL: the image must clearly show the SPECIFIC ITEM named in "nom" (e.g. if nom is a sword, show a sword — not armor, not a warrior)
  Must include: dark atmospheric background, dramatic lighting, highly detailed, no humans, isolated object on display

Mood rules:
- Choose ONE overall mood from: {moods_str}
- Must match the theme (weapons → epic, love items → romantic, mystery items → mysterious...)

IMPORTANT: All items must belong to the SAME category as the question. If the question is about swords, ALL items must be swords.

Reply EXCLUSIVELY in this JSON format, no extra text:
{{
    "question": "...",
    "mood": "...",
    "theme_image_prompt": "...",
    "items": [
        {{
            "nom": "...",
            "description": "...",
            "image_prompt": "..."
        }}
    ]
}}
"""

    try:
        response = ollama.generate(model=MODELE_LLM, prompt=prompt, format="json")
        data = json.loads(response['response'])
    except json.JSONDecodeError:
        clean = re.search(r'\{.*\}', response['response'], re.DOTALL)
        if not clean:
            print("❌ Impossible de parser le JSON retourné par le LLM")
            return None
        try:
            data = json.loads(clean.group())
        except json.JSONDecodeError:
            print("❌ JSON invalide même après nettoyage")
            return None
    except Exception as e:
        print(f"❌ Erreur Ollama : {e}")
        return None

    # ── Normalisation ──────────────────────────────────────────────────────
    question = (
        data.get("question") or
        data.get("Question") or
        data.get("title") or
        "Quiz"
    )
    mood = data.get("mood") or data.get("Mood") or QUIZ_MOOD
    if mood not in MOODS_DISPONIBLES:
        print(f"⚠️ Mood '{mood}' invalide, fallback sur '{QUIZ_MOOD}'")
        mood = QUIZ_MOOD

    theme_image_prompt = (
        data.get("theme_image_prompt") or
        data.get("cover_image_prompt") or
        data.get("theme_prompt") or
        "dark atmospheric hall, dramatic torchlight, cinematic composition, highly detailed"
    )

    armures_raw = (
        data.get("items") or
        data.get("armures") or
        data.get("reveals") or
        []
    )

    if len(armures_raw) < nb_armures:
        print(f"⚠️ Seulement {len(armures_raw)} items générés (attendu {nb_armures})")

    armures = []
    for a in armures_raw[:nb_armures]:
        armures.append({
            "nom"          : a.get("nom") or a.get("name") or a.get("title") or "Item Inconnu",
            "description"  : a.get("description") or a.get("desc") or a.get("text") or "",
            "image_prompt" : a.get("image_prompt") or a.get("prompt") or a.get("image") or "",
        })

    return {
        "question"           : question,
        "mood"               : mood,
        "theme_image_prompt" : theme_image_prompt,
        "armures"            : armures,
    }


def afficher_quiz_data(data):
    """Affiche joliment le résultat pour débugger."""
    if not data:
        print("❌ Aucune donnée à afficher")
        return

    print(f"❓ Question : {data['question']}")
    print(f"🎭 Mood     : {data['mood']}")
    print(f"🖼️  Couverture: {data.get('theme_image_prompt', '')[:70]}...")
    print(f"🛡️  Items    : {len(data['armures'])}")
    print("─────────────────────────────────────")
    for i, a in enumerate(data['armures']):
        print(f"  [{i+1}] {a['nom']}")
        print(f"       🎨 {a['image_prompt'][:70]}...")
        print()


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    print("🧪 Test génération contenu quiz...")
    print("─────────────────────────────────────")

    data = get_quiz_data()
    afficher_quiz_data(data)
