# ==========================================
# scheduler.py — Génération + publication automatique
# Appelle creer_tiktok() à intervalle régulier défini dans config.py
# ==========================================

import time
import schedule

from config   import TIKTOK_SCHEDULE_INTERVAL_HOURS
from pipeline import creer_tiktok


def run_pipeline():
    """Wrapper autour de creer_tiktok() avec gestion d'exception."""
    print("\n🔄 Lancement automatique du pipeline...")
    try:
        creer_tiktok()
    except Exception as e:
        print(f"❌ Erreur dans le pipeline (le scheduler continue) : {e}")


# Planifie l'exécution périodique
schedule.every(TIKTOK_SCHEDULE_INTERVAL_HOURS).hours.do(run_pipeline)

print(f"⏱️  Scheduler démarré — intervalle : {TIKTOK_SCHEDULE_INTERVAL_HOURS}h")
print("   Appuyer sur Ctrl+C pour arrêter.\n")

# Première exécution immédiate au démarrage
run_pipeline()

# Boucle principale
while True:
    schedule.run_pending()
    time.sleep(30)   # vérifie toutes les 30 secondes
