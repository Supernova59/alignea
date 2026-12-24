"""Pas à pas. Matrices de référence posées à la main (barème +1/-1/-1) ; le reste vérifie
des propriétés : chaque valeur est le maximum de ses calculs, le traceback rend l'alignement."""
import random

import pytest

from core.pas_a_pas import (DIAGONALE, GAUCHE, HAUT, LONGUEUR_MAX, ZERO, Probleme, est_remplie,
                            etapes_remplissage, etapes_traceback, expliquer_case, nettoyer, probleme_depuis_dict,
                            probleme_vers_dict, verifier_sequences)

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


def test_matrices_posees_a_la_main():
    assert GLOBAL.matrice == [[0, -1, -2], [-1, 1, 0], [-2, 0, 0]]
    assert LOCAL.matrice == [[0, 0, 0], [0, 0, 0], [0, 1, 0]]


def test_candidats_et_origines():
    assert GLOBAL.candidats(1, 2) == {DIAGONALE: (-1, -1, -2), HAUT: (-2, -1, -3),
                                       GAUCHE: (1, -1, 0)}
    assert GLOBAL.origines(1, 2) == [GAUCHE]
    assert GLOBAL.origines(0, 2) == [GAUCHE] and GLOBAL.origines(2, 0) == [HAUT]
    assert LOCAL.origines(1, 1) == [ZERO]


def _problemes():
    h = random.Random(3)
    for k in range(60):
        a, b = ("".join(h.choice("ACGT") for _ in range(h.randint(1, 9))) for _ in "ab")
        yield Probleme(a, b, ("global", "local")[k % 2], h.randint(1, 3), -h.randint(0, 3),
                       -h.randint(1, 3))


@pytest.mark.parametrize("p", list(_problemes()), ids=lambda p: f"{p.a}-{p.b}-{p.mode}")
def test_proprietes(p):
    for i, j in p.cases():
        assert p.matrice[i][j] == max(t for _, _, t in p.candidats(i, j).values())
        assert p.origines(i, j) and expliquer_case(p, i, j)
    etapes = etapes_traceback(p)
    fin, r = etapes[-1], p.resultat
    assert (fin["ligne_a"], fin["ligne_b"]) == (r["ligne_a"], r["ligne_b"])
    assert [e["case"] for e in etapes] == r["chemin"][::-1]
    # score recalculé colonne par colonne sur l'alignement reconstruit
    assert r["score"] == sum(p.indel if "-" in (x, y) else p.match if x == y else p.mismatch
                             for x, y in zip(fin["ligne_a"], fin["ligne_b"]))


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


def test_sequences_refusees():
    assert nettoyer(" ac g\n") == "ACG"
    verifier_sequences("A" * LONGUEUR_MAX, "A")
    for a, b, extrait in (("", "A", "séquence A"), ("A", "", "séquence B"), ("A-C", "A", "« - »"),
                          ("A" * (LONGUEUR_MAX + 1), "A", "maximum")):
        with pytest.raises(ValueError, match=extrait):
            verifier_sequences(a, b)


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
    assert "gratuits" in expliquer_case(SEMI, 2, 0)


# ------------------------------------------------ enregistrement dans une session
def test_probleme_enregistre():
    p = Probleme("AG", "AC", "local", 2, -3, -1)
    d = probleme_vers_dict(p)
    assert probleme_depuis_dict(d) == p
    for champs in ({"mode": "autre"}, {"match": "1"}, {"match": True}, {"indel": 1}, {"mismatch": -21}, {"a": 3}):
        with pytest.raises(ValueError, match="illisibles"):
            probleme_depuis_dict({**d, **champs})
    with pytest.raises(ValueError, match="séquence B"):
        probleme_depuis_dict({**d, "b": ""})
