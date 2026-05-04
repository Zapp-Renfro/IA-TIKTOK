# ==========================================
# modules/story.py — Génération histoire & mood
# Personnage célèbre aléatoire ou manuel
# Utilise Ollama (llama3) en local
# ==========================================

import ollama
import json
import re
import concurrent.futures
from config import (
    MODELE_LLM, LANGUE, NB_PHRASES_MIN, NB_PHRASES_MAX,
    MOODS_DISPONIBLES, PERSONNAGE, CATEGORIES_PERSONNAGES,
    LLM_MAX_RETRIES, LLM_TIMEOUT
)
from modules.history import charger_historique, sauvegarder_personnage

_CONTINUATION_STARTERS = (
    "and ", "but ", "as ", "while ", "when ", "then ", "so ", "yet ",
    "with ", "however,", "although ", "because ", "though ",
)

def _derniere_phrase_valide(phrase):
    """Vérifie que la dernière phrase est une vraie conclusion et non une suite interrompue."""
    phrase = phrase.strip()
    if len(phrase) < 20:
        return False
    if not phrase.endswith(('.', '!', '?')):
        return False
    return not any(phrase.lower().startswith(w) for w in _CONTINUATION_STARTERS)


def _prompts_sont_valides(prompts):
    """Vérifie que les prompts images sont des descriptions texte et non des URLs."""
    for p in prompts:
        if str(p).startswith(("http://", "https://", "www.")):
            return False
    return True


def get_story_data(theme=None, style="dramatic",
                   nb_phrases_min=NB_PHRASES_MIN, nb_phrases_max=NB_PHRASES_MAX):
    """
    Génère une histoire + prompts images + mood via Ollama.
    Le LLM choisit librement le nombre de phrases entre nb_phrases_min et nb_phrases_max.

    Validations dans la boucle de retry :
      - JSON parsable
      - nombre de phrases dans la fourchette et cohérent avec image_prompts
      - dernière phrase = vraie conclusion (pas une suite interrompue)

    Returns:
        dict (personnage, histoire, image_prompts, mood) ou None en cas d'échec
    """
    moods_str = " | ".join(MOODS_DISPONIBLES)

    # ── Choix du personnage ────────────────────────────────────────────────
    if PERSONNAGE:
        personnage_prompt = (
            f"The main character is: {PERSONNAGE}. "
            f"Base the story on real facts or known elements about this person."
        )
    else:
        categories_str = ", ".join(CATEGORIES_PERSONNAGES)
        historique = charger_historique()
        eviter_str = ""
        if historique:
            eviter_str = f" AVOID these characters who have already been featured: {', '.join(historique)}."
        personnage_prompt = (
            f"Choose a famous real historical character from one of these categories: {categories_str}. "
            f"Pick someone unexpected and interesting — not always the most obvious choice.{eviter_str}"
        )

    # ── Contexte optionnel ─────────────────────────────────────────────────
    theme_prompt = f"Story context: {theme}" if theme else "Choose a compelling moment or chapter of this character's life."

    prompt = f"""
You are a narrator for a viral TikTok history channel with millions of followers.
You reveal surprising true stories about famous historical figures.
Your style: factual, emotional, gripping — like a secret whispered to the viewer.

{personnage_prompt}

{theme_prompt}

Write a story of {nb_phrases_min} to {nb_phrases_max} sentences about a defining moment in this character's life.
Choose the number of sentences freely between {nb_phrases_min} and {nb_phrases_max} based on story richness.
Each sentence: 20-30 words — keep them concise so the video stays under 70 seconds total.
Overall tone: {style}
Language: {LANGUE}

Story rules:
- First sentence: start with "That's the story of [full name]..." or "Few people know that [full name]..."
- Each sentence must state a SPECIFIC fact, event, date, or place — no vague generalities
- Build a clear arc: context → conflict or challenge → turning point → legacy or consequence
- Include at least one surprising or little-known detail the viewer would not expect
- LAST SENTENCE: must be a COMPLETE CONCLUSION — a legacy, a lesson, or an echo that resonates today. It must close the story definitively. Never end mid-action, mid-thought, or with a continuation word like "and", "but", "as", "while".
- Vary rhythm: mix short punchy lines with longer descriptive ones
- Write as a passionate narrator, never as a textbook

Image prompt rules:
- CRITICAL: image_prompts AND image_types must contain EXACTLY the same number of items as histoire
- One image prompt per sentence, illustrating exactly that scene
- Index 0 : ALWAYS "character" (establishes the visual anchor for the whole sequence)
- STRICT RULE: After index 0, maximum ONE additional image can be "character". All others MUST be "wide" or "environment". If you have 3 images: use character once more maximum. If you have 5 images: use character at most once more. Prioritize scene variety.
- For each subsequent sentence, choose the type:
    * "character" → ONLY if the sentence is exclusively about the character's face, emotion, or intimate action — use sparingly (max 1 after index 0)
    * "wide" → sentence about a PLACE, BATTLE, CROWD, CITY, or large historical scene
    * "environment" → sentence about a CONCEPT, SYMBOL, OBJECT, LANDSCAPE, or abstract idea
- Ask yourself: "If I had to illustrate this sentence with ONE image, what would fill 90% of the frame?"
    → A grand historical scene with crowds or architecture → "wide"
    → A landscape, an object, a symbol, a place with no people → "environment"
    → Absolutely requires a close-up of the character → "character" (use sparingly)
- Each image prompt MUST be a full descriptive sentence of 15 to 25 words — NEVER a keyword, slug, or short label
- BAD: "mary-seacole" or "crimean-war-battlefield" — these are WRONG
- GOOD: "A determined dark-skinned woman in Victorian nurse clothing, her eyes filled with compassion, oil painting"
- GOOD: "Vast smoke-filled battlefield at dusk, rows of white military tents, soldiers moving in the distance"
- GOOD: "Ancient stone ruins of a Jamaican village at sunrise, lush tropical vegetation, golden light"
- For "character" prompts: describe skin tone, hair, clothing of the era, facial expression, pose
- For "environment" prompts: describe ONLY the place, object, or landscape — ZERO human figures, ZERO faces, ZERO bodies. If you mention a person, it is WRONG.
- For "wide" prompts: describe a grand historical SCENE — architecture, battlefield, crowd, city. The main character must NOT be identifiable. Any person in the frame is tiny and anonymous in the background. NEVER describe a named person's face or expression in a "wide" prompt.
- Always include era-appropriate details: clothing style, architecture, lighting, atmosphere
- Do NOT include text, subtitles, watermarks, or anachronistic elements

Mood rules:
- Choose EXACTLY one mood from this list: {moods_str}

TikTok metadata rules:
- titre: a short punchy hook under 100 characters — makes the viewer NEED to watch
- hashtags: a list of 5 to 8 relevant hashtags (include the # symbol), e.g. ["#history", "#storytime", "#cleopatra", "#fyp", "#ancientworld"]
- description: a TikTok caption under 150 characters — intriguing, short, hooks the viewer. Do NOT include hashtags here.

Reply EXCLUSIVELY in this JSON format, no extra text:
{{
    "personnage": "full name of the chosen character",
    "histoire": ["sentence 1", "sentence 2", ..., "sentence N"],
    "image_prompts": ["image prompt 1", "image prompt 2", ..., "image prompt N"],
    "image_types": ["character", "environment", "wide", ...],
    "mood": "one mood from the list",
    "titre": "catchy title under 100 characters",
    "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"],
    "description": "TikTok caption under 150 characters"
}}
IMPORTANT: histoire, image_prompts, and image_types must all have the SAME number of items (between {nb_phrases_min} and {nb_phrases_max}).
image_types values must be ONLY: "character", "wide", or "environment". First item must be "character".
"""

    for attempt in range(LLM_MAX_RETRIES):
        suite = f"(tentative {attempt + 1}/{LLM_MAX_RETRIES})"

        # ── 1. Appel Ollama ────────────────────────────────────────────────
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as _ex:
                _fut = _ex.submit(ollama.generate, model=MODELE_LLM, prompt=prompt, format="json")
                response = _fut.result(timeout=LLM_TIMEOUT)
        except concurrent.futures.TimeoutError:
            print(f"❌ Timeout Ollama ({LLM_TIMEOUT}s) {suite}{', nouvelle tentative...' if attempt < LLM_MAX_RETRIES - 1 else ' — abandon'}")
            if attempt == LLM_MAX_RETRIES - 1:
                return None
            continue
        except Exception as e:
            print(f"❌ Erreur Ollama {suite} : {e}")
            if attempt == LLM_MAX_RETRIES - 1:
                return None
            continue

        # ── 2. Parse JSON ──────────────────────────────────────────────────
        raw = None
        try:
            raw = json.loads(response['response'])
        except json.JSONDecodeError:
            match = re.search(r'\{.*\}', response['response'], re.DOTALL)
            if match:
                try:
                    raw = json.loads(match.group())
                except json.JSONDecodeError:
                    pass

        if raw is None:
            print(f"⚠️ JSON invalide {suite}{', nouvelle tentative...' if attempt < LLM_MAX_RETRIES - 1 else ' — abandon'}")
            if attempt == LLM_MAX_RETRIES - 1:
                return None
            continue

        # ── 3. Normalisation ───────────────────────────────────────────────
        histoire = (raw.get("histoire") or raw.get("Histoire") or
                    raw.get("story")    or raw.get("Story")    or [])
        prompts  = (raw.get("image_prompts") or raw.get("Image_prompts") or
                    raw.get("images")        or [])

        # ── 4. Validation nombre de phrases et cohérence ───────────────────
        nb   = len(histoire)
        nb_p = len(prompts)
        n    = min(nb, nb_p)

        if n == 0:
            print(f"❌ Aucune phrase générée {suite}")
            if attempt == LLM_MAX_RETRIES - 1:
                return None
            continue

        if n < nb_phrases_min:
            # Pas assez de contenu même après troncature → retry
            msg = f"⚠️ {nb} phrases / {nb_p} prompts (cohérent={n} < min={nb_phrases_min}) {suite}"
            if attempt < LLM_MAX_RETRIES - 1:
                print(f"{msg}, nouvelle tentative...")
                continue
            histoire, prompts = histoire[:n], prompts[:n]
            print(f"{msg} — accepté à {n} phrases")
        elif nb != nb_p:
            # Longueurs différentes mais contenu suffisant → tronquer sans retry
            histoire, prompts = histoire[:n], prompts[:n]
            print(f"⚠️ {nb} phrases / {nb_p} prompts {suite} — tronqué à {n}")

        nb = len(histoire)  # mise à jour après troncature éventuelle

        # ── 5. Validation des prompts images (pas des URLs) ───────────────
        if not _prompts_sont_valides(prompts):
            if attempt < LLM_MAX_RETRIES - 1:
                print(f"⚠️ Prompts images invalides (URLs détectées) {suite}, nouvelle tentative...")
                continue
            print("⚠️ Prompts images toujours invalides après max tentatives — abandon")
            return None

        # ── 7. Validation de la fin ────────────────────────────────────────
        if not _derniere_phrase_valide(histoire[-1]):
            if attempt < LLM_MAX_RETRIES - 1:
                print(f"⚠️ Fin incomplète {suite}, nouvelle tentative...")
                continue
            print("⚠️ Fin potentiellement incomplète (max tentatives atteint)")

        # ── 8. Mood ────────────────────────────────────────────────────────
        mood = raw.get("mood") or raw.get("Mood") or MOODS_DISPONIBLES[0]
        if mood not in MOODS_DISPONIBLES:
            print(f"⚠️ Mood '{mood}' non reconnu, fallback sur '{MOODS_DISPONIBLES[0]}'")
            mood = MOODS_DISPONIBLES[0]

        personnage = (raw.get("personnage") or raw.get("Personnage") or
                      raw.get("character") or "Unknown")

        # ── 9. Types d'images ─────────────────────────────────────────────
        _valid_types = {"character", "wide", "environment"}
        image_types_raw = raw.get("image_types") or []
        image_types = [
            t if t in _valid_types else "character"
            for t in image_types_raw
        ]
        # Alignement sur histoire : tronquer si trop long, compléter si trop court
        if len(image_types) > nb:
            image_types = image_types[:nb]
        elif len(image_types) < nb:
            image_types = image_types + ["character"] * (nb - len(image_types))
        # L'image ancre (index 0) doit toujours être un personnage
        if image_types:
            image_types[0] = "character"

        # Max 1 "character" supplémentaire après l'index 0 — imposé en code
        # Le LLM (llama3) ne respecte pas cette règle de manière fiable
        _types_alternatifs = ["wide", "environment"]
        _alt_idx = 0
        _char_extra = 0
        for i in range(1, len(image_types)):
            if image_types[i] == "character":
                _char_extra += 1
                if _char_extra > 1:
                    image_types[i] = _types_alternatifs[_alt_idx % len(_types_alternatifs)]
                    _alt_idx += 1

        # ── 10. Métadonnées TikTok ─────────────────────────────────────────
        titre      = (raw.get("titre") or raw.get("title") or "")[:100]
        hashtags   = raw.get("hashtags") or []
        if isinstance(hashtags, str):
            hashtags = hashtags.split()
        hashtags   = [h if h.startswith("#") else f"#{h}" for h in hashtags]
        description = (raw.get("description") or "")[:150]

        sauvegarder_personnage(personnage)

        return {
            "personnage"    : personnage,
            "histoire"      : histoire,
            "image_prompts" : prompts,
            "image_types"   : image_types,
            "mood"          : mood,
            "titre"         : titre,
            "hashtags"      : hashtags,
            "description"   : description,
        }

    return None


def afficher_story_data(data):
    """Affiche joliment le résultat de get_story_data() pour débugger."""
    if not data:
        print("❌ Aucune donnée à afficher")
        return

    print(f"🧑 Personnage   : {data.get('personnage', 'N/A')}")
    print(f"🎭 Mood détecté : {data['mood']}")
    if data.get('titre'):
        print(f"🏷️  Titre        : {data['titre']}")
    if data.get('description'):
        print(f"📝 Description  : {data['description']}")
    if data.get('hashtags'):
        print(f"#️⃣  Hashtags     : {' '.join(data['hashtags'])}")
    print("─────────────────────────────────────")
    print("📖 HISTOIRE :")
    for i, phrase in enumerate(data['histoire']):
        print(f"  {i+1}. {phrase}")
    print("\n🖼️ PROMPTS IMAGES :")
    types = data.get('image_types', [])
    for i, prompt in enumerate(data['image_prompts']):
        t = types[i] if i < len(types) else "?"
        print(f"  {i+1}. [{t}] {prompt}")


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    from config import STYLE_HISTOIRE, NB_PHRASES_MIN, NB_PHRASES_MAX, PERSONNAGE

    print(f"🎭 Style    : {STYLE_HISTOIRE}")
    print(f"📏 Phrases  : {NB_PHRASES_MIN} à {NB_PHRASES_MAX}")
    print(f"🧑 Personnage : {'Aléatoire (LLM)' if not PERSONNAGE else PERSONNAGE}")
    print("─────────────────────────────────────")

    data = get_story_data(style=STYLE_HISTOIRE,
                          nb_phrases_min=NB_PHRASES_MIN, nb_phrases_max=NB_PHRASES_MAX)
    afficher_story_data(data)