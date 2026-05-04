# ==========================================
# tiktok_publisher.py — Publication TikTok
# Upload la vidéo finale via tiktok-uploader (Playwright / cookies)
# ==========================================

import os


def publish_to_tiktok(video_path: str, description: str) -> bool:
    """
    Publie une vidéo sur TikTok via tiktok-uploader.

    Le comportement dépend de TIKTOK_ENABLED dans config.py :
        - False → aucune action, retourne True (pipeline non bloqué)
        - True  → upload réel via Playwright + cookies

    Args:
        video_path  : chemin absolu ou relatif vers le fichier .mp4
        description : texte de la caption (TIKTOK_DESCRIPTION_SUFFIX est ajouté automatiquement)

    Returns:
        True  : publication réussie (ou désactivée)
        False : erreur lors de la publication
    """
    # Import lazy — évite de charger Playwright si TIKTOK_ENABLED = False
    from config import TIKTOK_ENABLED, TIKTOK_COOKIES_PATH, TIKTOK_DESCRIPTION_SUFFIX

    if not TIKTOK_ENABLED:
        print("⏭️  Publication TikTok désactivée (TIKTOK_ENABLED = False)")
        return True

    # Validation du fichier vidéo
    if not video_path or not os.path.isfile(video_path):
        print(f"❌ Fichier vidéo introuvable pour la publication : {video_path}")
        return False

    # Validation du fichier cookies
    if not os.path.isfile(TIKTOK_COOKIES_PATH):
        print(f"❌ Fichier cookies introuvable : {TIKTOK_COOKIES_PATH}")
        print("   → Exporter les cookies TikTok avec l'extension 'Get cookies.txt LOCALLY'")
        print(f"   → Placer le fichier à : {os.path.abspath(TIKTOK_COOKIES_PATH)}")
        return False

    # Construction de la description finale
    description_complete = description.rstrip() + TIKTOK_DESCRIPTION_SUFFIX

    print(f"\n📤 Publication TikTok en cours...")
    print(f"   Fichier     : {video_path}")
    print(f"   Description : {description_complete[:80]}{'...' if len(description_complete) > 80 else ''}")

    try:
        from tiktok_uploader.upload import upload_video

        # 1er essai : avec description
        failed = upload_video(
            filename=video_path,
            description=description_complete,
            cookies=TIKTOK_COOKIES_PATH,
        )

        # upload_video() retourne la liste des fichiers en échec (vide = succès)
        if not failed:
            print("✅ Vidéo publiée sur TikTok avec succès !")
            print(f"   Fichier    : {video_path}")
            print(f"   Caption    : {description_complete[:80]}{'...' if len(description_complete) > 80 else ''}")
            return True

        # 2e essai : sans description (contourne les bugs de sélecteur)
        print("⚠️  Échec avec description — nouvel essai sans description...")
        failed = upload_video(
            filename=video_path,
            description=None,
            cookies=TIKTOK_COOKIES_PATH,
        )

        if not failed:
            print("✅ Vidéo publiée sur TikTok (sans description — à ajouter manuellement)")
            print(f"   Caption à copier : {description_complete[:100]}")
            return True

        print(f"❌ Échec de la publication TikTok après 2 tentatives")
        print("   → Re-exporter les cookies depuis le navigateur (connexion TikTok requise)")
        return False

    except Exception as e:
        print(f"❌ Échec de la publication TikTok : {e}")
        print("   → Vérifier que les cookies sont valides et non expirés")
        return False
