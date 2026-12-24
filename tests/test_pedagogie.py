"""Mode pédagogique. Matrices de référence posées à la main (barème +1/-1/-1) ; le reste vérifie
des propriétés : chaque valeur est le maximum de ses calculs, le traceback rend l'alignement."""
import random

import pytest

from core.pedagogie import (DIAGONALE, FAUX, GAUCHE, HAUT, JUSTE, LONGUEUR_MAX, REPORT, ZERO,
                            Probleme, candidats, corriger, diagnostiquer, est_remplie, etapes_remplissage,
                            etapes_traceback, exercice_aleatoire, expliquer_case, indice, nettoyer, origines,
                            verifier_sequences)

#        –   A   G
#   –    0  -1  -2
#   A   -1   1   0
#   C   -2   0   0
GLOBAL = Probleme("AG", "AC")
#        –   A   C
#   –    0   0   0
#   G    0   0   0      (tous les calculs valent -1 : plancher)
#   A    0   1   0
LOCAL = Probleme("AC", "GA", "local")


def copie(p):
    return {(i, j): p.matrice[i][j] for i, j in p.cases()}


def test_matrices_posees_a_la_main():
    assert GLOBAL.matrice == [[0, -1, -2], [-1, 1, 0], [-2, 0, 0]]
    assert LOCAL.matrice == [[0, 0, 0], [0, 0, 0], [0, 1, 0]]


def test_candidats_et_origines():
    assert candidats(GLOBAL, 1, 2) == {DIAGONALE: (-1, -1, -2), HAUT: (-2, -1, -3),
                                       GAUCHE: (1, -1, 0)}
    assert origines(GLOBAL, 1, 2) == [GAUCHE]
    assert origines(GLOBAL, 0, 2) == [GAUCHE] and origines(GLOBAL, 2, 0) == [HAUT]
    assert origines(LOCAL, 1, 1) == [ZERO]


def _problemes():
    h = random.Random(3)
    for k in range(60):
        a, b = ("".join(h.choice("ACGT") for _ in range(h.randint(1, 9))) for _ in "ab")
        yield Probleme(a, b, ("global", "local")[k % 2], h.randint(1, 3), -h.randint(0, 3),
                       -h.randint(1, 3))


@pytest.mark.parametrize("p", list(_problemes()), ids=lambda p: f"{p.a}-{p.b}-{p.mode}")
def test_proprietes(p):
    for i, j in p.cases():
        assert p.matrice[i][j] == max(t for _, _, t in candidats(p, i, j).values())
        assert origines(p, i, j) and expliquer_case(p, i, j)
    etapes = etapes_traceback(p)
    fin, r = etapes[-1], p.resultat
    assert (fin["ligne_a"], fin["ligne_b"]) == (r["ligne_a"], r["ligne_b"])
    assert [e["case"] for e in etapes] == r["chemin"][::-1]
    # score recalculé colonne par colonne sur l'alignement reconstruit
    assert r["score"] == sum(p.indel if "-" in (x, y) else p.match if x == y else p.mismatch
                             for x, y in zip(fin["ligne_a"], fin["ligne_b"]))
    assert set(corriger(p, copie(p)).values()) == {JUSTE}


def test_traceback_pas_a_pas():
    etapes = etapes_traceback(GLOBAL)
    assert [(e["case"], e["ligne_a"], e["ligne_b"]) for e in etapes] == [
        ((2, 2), "", ""), ((1, 1), "G", "C"), ((0, 0), "AG", "AC")]
    assert "en bas à droite" in etapes[0]["texte"] and "mismatch" in etapes[1]["texte"]
    assert "complet" in etapes[-1]["texte"]


def test_traceback_egalite_et_gap():
    # A contre AA : la dernière case vaut 0 par la diagonale (-1+1) comme par le haut (1-1)
    etapes = etapes_traceback(Probleme("A", "AA"))
    assert "À égalité avec le haut" in etapes[1]["texte"]
    assert "gap dans A" in etapes[2]["texte"]


def test_traceback_local():
    etapes = etapes_traceback(LOCAL)
    assert "plus grand score" in etapes[0]["texte"] and "s'arrête ici" in etapes[-1]["texte"]
    # A contre ACA : deux cases valent 1
    assert "1 autre case a le même score" in etapes_traceback(Probleme("A", "ACA", "local"))[0]["texte"]
    seule = etapes_traceback(Probleme("A", "C", "local"))
    assert len(seule) == 1 and "aucun alignement" in seule[0]["texte"]


def test_erreur_et_report():
    # (0, 2) faux ; (1, 2) = -1 + ... : avec 5 au-dessus, le calcul honnête donne 5 - 1 = 4
    valeurs = {**copie(GLOBAL), (0, 2): 5, (1, 2): 4}
    etats = corriger(GLOBAL, valeurs)
    assert etats[0, 2] == FAUX and etats[1, 2] == REPORT and etats[1, 1] == JUSTE
    texte = diagnostiquer(GLOBAL, 1, 2, valeurs)
    assert "ton calcul est bon" in texte and "ligne –, colonne G2" in texte


@pytest.mark.parametrize("p, case, valeur, extrait", [
    (GLOBAL, (0, 2), 0, "comme en local"),
    (GLOBAL, (0, 2), -1, "un seul indel"),
    (GLOBAL, (0, 2), 2, "pas le signe"),
    (GLOBAL, (1, 2), -3, "le calcul par le haut"),
    (GLOBAL, (1, 2), 1, "sans ajouter l'indel"),
    (GLOBAL, (1, 1), -1, "les deux lettres sont identiques"),
    (GLOBAL, (2, 2), 2, "les lettres diffèrent"),
    (Probleme("C", "A"), (1, 1), 0, "sans ajouter le mismatch"),
    (Probleme("C", "A"), (1, 1), 0, "n'existe qu'en local"),
    (LOCAL, (1, 1), -1, "oublié le plancher"),
    (LOCAL, (2, 1), 0, "au moins un déplacement"),
    (LOCAL, (0, 2), -2, "cumulé les indels comme en global"),
    (GLOBAL, (1, 1), 9, "je ne reconnais pas"),
])
def test_causes(p, case, valeur, extrait):
    valeurs = {**copie(p), case: valeur}
    assert corriger(p, valeurs)[case] == FAUX
    texte = diagnostiquer(p, *case, valeurs)
    assert extrait in texte
    assert texte.count("Erreur probable") <= 1 and texte.count("possibilité") <= 1


def test_indice_ne_donne_pas_la_reponse():
    assert "remplis d'abord" in indice(GLOBAL, 1, 1, {(0, 1): -1})
    texte = indice(GLOBAL, 1, 1, {(0, 1): -1, (1, 0): -1})
    assert texte.count("= ?") == 3 and "= 1" not in texte
    assert "0 + 1" in texte and "−1 − 1" in texte


def test_sequences_refusees():
    assert nettoyer(" ac g\n") == "ACG"
    verifier_sequences("A" * LONGUEUR_MAX, "A")
    for a, b, extrait in (("", "A", "séquence A"), ("A", "", "séquence B"), ("A-C", "A", "« - »"),
                          ("A" * (LONGUEUR_MAX + 1), "A", "maximum")):
        with pytest.raises(ValueError, match=extrait):
            verifier_sequences(a, b)


def test_exercice_aleatoire():
    for graine in range(50):
        a, b = exercice_aleatoire(random.Random(graine))
        assert len(a) == 5 and len(b) == 4 and set(a + b) <= set("ACGT")


# ------------------------------------------------ semi-global, remplissage, choix du chemin
SEMI = Probleme("ACG", "CG", "semi-global")      # matrice posée à la main dans test_pd.py


def test_traceback_semi_global():
    etapes = etapes_traceback(SEMI)
    assert [(e["case"], e["ligne_a"], e["ligne_b"]) for e in etapes] == [
        ((2, 3), "", ""), ((1, 2), "G", "G"), ((0, 1), "ACG", "-CG")]
    assert "dernière ligne" in etapes[0]["texte"]
    assert "(A, séquence A) sont en face de gaps gratuits" in etapes[-1]["texte"]
    # TTACG / ACGCC : la fin de B (CC) dépasse, elle est affichée dès le départ
    depart = etapes_traceback(Probleme("TTACG", "ACGCC", "semi-global"))[0]
    assert (depart["ligne_a"], depart["ligne_b"]) == ("--", "CC") and "(CC, séquence B)" in depart["texte"]


def test_traceback_suit_le_chemin_choisi():
    for k, p in enumerate(_problemes()):
        p = Probleme(p.a, p.b, ("global", "semi-global", "local")[k % 3], p.match, p.mismatch, p.indel)
        for chemin in p.chemins_optimaux(20).liste:
            etapes = etapes_traceback(p, chemin)
            assert [e["case"] for e in etapes] == chemin[::-1]
            assert (etapes[-1]["ligne_a"], etapes[-1]["ligne_b"]) == p.alignement(chemin)
            for avant, e in zip(etapes, etapes[1:]):
                assert e["case"] in e["retenues"] and set(e["retenues"]) <= set(e["sources"])
                assert e["ligne_a"].endswith(avant["ligne_a"])


def test_remplissage_pas_a_pas():
    etapes = etapes_remplissage(GLOBAL)
    # première ligne, première colonne, puis les 4 cases intérieures
    assert [e["case"] for e in etapes[2:]] == [(1, 1), (1, 2), (2, 1), (2, 2)]
    remplies = [sum(est_remplie(e, i, j) for i in range(3) for j in range(3)) for e in etapes]
    assert remplies == [3, 5, 6, 7, 8, 9]
    assert "se cumule" in etapes[0]["texte"]
    assert etapes[3]["sources"] == [(0, 1), (0, 2), (1, 1)] and etapes[3]["retenues"] == [(1, 1)]
    assert "gratuits" in etapes_remplissage(SEMI)[0]["texte"]
    assert "n'importe où" in etapes_remplissage(LOCAL)[0]["texte"]
    assert all(est_remplie(etapes_traceback(GLOBAL)[0], i, j) for i in range(3) for j in range(3))


def test_bords_en_semi_global():
    valeurs = {(0, 2): -2}
    assert corriger(SEMI, valeurs) == {(0, 2): FAUX}
    assert "comme en global. En semi-global" in diagnostiquer(SEMI, 0, 2, valeurs)
    assert "gratuits" in indice(SEMI, 0, 2, {}) and "gratuits" in expliquer_case(SEMI, 2, 0)
