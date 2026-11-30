"""Réglage « stringence » du dotplot (seuil = nombre minimum de correspondances dans la
fenêtre, passé à core.dotplot.dotplot). Logique pure, sans Qt, testée dans
tests/test_stringence.py.

Défauts mesurés sur les thiorédoxines (~50 % d'identité) et des séquences aléatoires :
ADN 8 sur 8 (exact) ; protéines fenêtre 11, seuil 6 (diagonale visible, bruit ≈ 0,001 %).
"""
DEFAUTS = {"nucleotide": (8, 8), "proteine": (11, 6)}


def nature(types):
    """'proteine' si une des séquences chargées est une protéine, 'nucleotide' sinon
    (y compris quand rien n'est chargé). types : valeurs de core.alignement.type_sequence ou None."""
    return "proteine" if "proteine" in types else "nucleotide"


def stringence_par_defaut(types):
    """(fenêtre, seuil) par défaut selon la nature des séquences chargées."""
    return DEFAUTS[nature(types)]


def ajuster_seuil(seuil, ancienne_fenetre, nouvelle_fenetre):
    """Seuil après un changement de fenêtre : un seuil exact (égal à la fenêtre) le reste,
    sinon il est conservé dans la limite de la nouvelle fenêtre."""
    if seuil >= ancienne_fenetre:
        return nouvelle_fenetre
    return max(1, min(seuil, nouvelle_fenetre))
