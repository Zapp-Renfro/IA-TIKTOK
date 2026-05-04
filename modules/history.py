# ==========================================
# modules/history.py — Historique des personnages générés
# Évite de répéter le même personnage sur plusieurs vidéos
# ==========================================

import json
import os

_HISTORY_PATH = "output/history.json"


def charger_historique() -> list[str]:
    """Retourne la liste des personnages déjà utilisés."""
    if not os.path.isfile(_HISTORY_PATH):
        return []
    try:
        with open(_HISTORY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def sauvegarder_personnage(nom: str):
    """Ajoute un personnage à l'historique (si pas déjà présent)."""
    historique = charger_historique()
    if nom and nom not in historique:
        historique.append(nom)
        os.makedirs(os.path.dirname(_HISTORY_PATH), exist_ok=True)
        with open(_HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(historique, f, ensure_ascii=False, indent=2)
        print(f"📚 Historique mis à jour : {len(historique)} personnage(s) au total")


def afficher_historique():
    """Affiche la liste des personnages déjà générés."""
    historique = charger_historique()
    if not historique:
        print("📚 Historique vide — aucun personnage généré pour l'instant")
        return
    print(f"📚 Personnages déjà générés ({len(historique)}) :")
    for i, nom in enumerate(historique, 1):
        print(f"   {i:2}. {nom}")


# ===== TEST ISOLÉ =====
if __name__ == "__main__":
    afficher_historique()
