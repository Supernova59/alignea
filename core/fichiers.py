"""Garde-fous sur les fichiers lus par Alignea (logique pure, sans Qt)."""
import os

TAILLE_MAX = 200 * 1024 * 1024      # 200 Mo : au-delà, la lecture en mémoire devient risquée


def verifier_taille(chemin, maximum=TAILLE_MAX):
    """Lève ValueError si le fichier dépasse `maximum` octets (message lisible)."""
    taille = os.path.getsize(chemin)
    if taille > maximum:
        raise ValueError(f"fichier trop volumineux : {taille / 1024 ** 2:.0f} Mo "
                         f"(maximum {maximum / 1024 ** 2:.0f} Mo) — {os.path.basename(chemin)}")
    return taille
