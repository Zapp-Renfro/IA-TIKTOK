# ==========================================
# batch.py — Génération en série de vidéos TikTok
# Usage : python batch.py
#         python batch.py --count 3
# ==========================================

import argparse
import time
from pipeline import creer_tiktok

PAUSE_ENTRE_RUNS = 30   # secondes entre deux runs (laisse la VRAM se vider)


def main():
    parser = argparse.ArgumentParser(description="Génère N vidéos TikTok d'affilée")
    parser.add_argument("--count", type=int, default=1, help="Nombre de vidéos à générer (défaut : 1)")
    args = parser.parse_args()

    total    = args.count
    reussies = []
    echecs   = []

    print("╔══════════════════════════════════════╗")
    print(f"║        IA-TIKTOK  —  BATCH  ({total:02d})      ║")
    print("╚══════════════════════════════════════╝\n")

    for i in range(total):
        print(f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print(f"  Vidéo {i + 1} / {total}")
        print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

        try:
            video = creer_tiktok()
            if video:
                reussies.append(video)
                print(f"✅ Vidéo {i + 1} terminée : {video}")
            else:
                echecs.append(i + 1)
                print(f"❌ Vidéo {i + 1} échouée (pipeline retourné None)")
        except Exception as e:
            echecs.append(i + 1)
            print(f"❌ Vidéo {i + 1} échouée : {e}")

        if i < total - 1:
            print(f"\n⏳ Pause {PAUSE_ENTRE_RUNS}s avant la prochaine vidéo...")
            time.sleep(PAUSE_ENTRE_RUNS)

    # ── Résumé ─────────────────────────────────────────────────────────────
    print("\n╔══════════════════════════════════════╗")
    print("║            RÉSUMÉ BATCH              ║")
    print("╚══════════════════════════════════════╝")
    print(f"  ✅ Réussies : {len(reussies)} / {total}")
    if echecs:
        print(f"  ❌ Échecs   : vidéos {echecs}")
    for v in reussies:
        print(f"     → {v}")


if __name__ == "__main__":
    main()
