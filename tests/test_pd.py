"""core.pd vérifié par deux références indépendantes :
- l'énumération exhaustive de tous les alignements de courtes séquences, notés colonne par
  colonne (aucune programmation dynamique) : score, liste et nombre des alignements optimaux ;
- Biopython, pour le score de séquences plus longues."""
import random
from functools import lru_cache

import pytest
from Bio.Align import PairwiseAligner

from core.pd import (DIAGONALE, GAUCHE, GLOBAL, HAUT, LOCAL, MODES, SEMI, ZERO, Probleme,
                     matrice_pd)


# ------------------------------------------------ énumération exhaustive
@lru_cache(None)
def tous_alignements(a, b):
    """Tous les alignements de a et b, sans colonne « gap contre gap »."""
    if not a and not b:
        return [("", "")]
    sortie = []
    if a and b:
        sortie += [(a[0] + x, b[0] + y) for x, y in tous_alignements(a[1:], b[1:])]
    if a:
        sortie += [(a[0] + x, "-" + y) for x, y in tous_alignements(a[1:], b)]
    if b:
        sortie += [("-" + x, b[0] + y) for x, y in tous_alignements(a, b[1:])]
    return sortie


def cout(x, y, p):
    return p.indel if "-" in (x, y) else p.match if x == y else p.mismatch


def colonnes_libres(la, lb):
    """Longueur du gap placé tout au début (d'une seule des deux séquences)."""
    ligne = la if la[:1] == "-" else lb
    return len(ligne) - len(ligne.lstrip("-"))


def note(la, lb, p):
    couts = [cout(x, y, p) for x, y in zip(la, lb)]
    if p.mode == SEMI:
        debut, fin = colonnes_libres(la, lb), colonnes_libres(la[::-1], lb[::-1])
        couts = couts[debut:len(couts) - fin]
    return sum(couts)


def optimaux(p):
    """(score, {alignements optimaux}) ; en local, (début en A, début en B, lignes)."""
    if p.mode != LOCAL:
        notes = {(la, lb): note(la, lb, p) for la, lb in tous_alignements(p.a, p.b)}
        meilleur = max(notes.values())
        return meilleur, {x for x, s in notes.items() if s == meilleur}
    notes = {}
    for i in range(len(p.a)):
        for j in range(len(p.b)):
            for k in range(i + 1, len(p.a) + 1):
                for l in range(j + 1, len(p.b) + 1):
                    for la, lb in tous_alignements(p.a[i:k], p.b[j:l]):
                        couts = [cout(x, y, p) for x, y in zip(la, lb)]
                        # Smith-Waterman s'arrête au premier 0 : aucun début de somme nulle
                        if all(sum(couts[:c]) > 0 for c in range(1, len(couts))):
                            notes[i, j, la, lb] = sum(couts)
    meilleur = max([0, *notes.values()])
    return meilleur, {x for x, s in notes.items() if s == meilleur} if meilleur else set()


def alignements_trouves(p, chemins):
    if p.mode != LOCAL:
        return [p.alignement(c) for c in chemins]
    return [(c[0][1], c[0][0], *p.alignement(c)) for c in chemins]


def _problemes(graine, nombre, longueur, alphabet="ACGT"):
    h = random.Random(graine)
    for k in range(nombre):
        a, b = ("".join(h.choice(alphabet) for _ in range(h.randint(1, longueur))) for _ in "ab")
        yield Probleme(a, b, MODES[k % 3], h.randint(1, 3), -h.randint(0, 3), -h.randint(1, 3))


@pytest.mark.parametrize("alphabet", ["ACGT", "AC", "A"])
def test_tous_les_chemins_contre_l_enumeration_exhaustive(alphabet):
    for p in _problemes(len(alphabet), 90, 5, alphabet):
        score, attendus = optimaux(p)
        r = p.chemins_optimaux(limite=10_000)
        trouves = alignements_trouves(p, r.liste)
        assert p.resultat["score"] == score, p
        assert len(trouves) == len(set(trouves)) == r.total, p
        assert set(trouves) == attendus, p


def test_scores_contre_biopython():
    for p in _problemes(11, 150, 40):
        al = PairwiseAligner(mode="local" if p.mode == LOCAL else "global", match_score=p.match,
                             mismatch_score=p.mismatch, open_gap_score=p.indel,
                             extend_gap_score=p.indel)
        if p.mode == SEMI:
            al.end_gap_score = 0
        assert p.resultat["score"] == al.score(p.a, p.b), p


# ------------------------------------------------ cas posés à la main (+1/-1/-1)
#        –   A   C   G
#   –    0   0   0   0
#   C    0  -1   1   0
#   G    0  -1   0   2
SEMI_MAIN = Probleme("ACG", "CG", SEMI)


def test_semi_global_a_la_main():
    r = matrice_pd("ACG", "CG", SEMI)
    assert r["matrice"] == [[0, 0, 0, 0], [0, -1, 1, 0], [0, -1, 0, 2]]
    assert (r["score"], r["ligne_a"], r["ligne_b"]) == (2, "ACG", "-CG")
    assert r["chemin"] == [(0, 1), (1, 2), (2, 3)]


def test_semi_global_debordements_des_deux_cotes():
    # la fin de A chevauche le début de B : les deux débordements sont gratuits
    r = matrice_pd("TTACG", "ACGCC", SEMI)
    assert (r["score"], r["ligne_a"], r["ligne_b"]) == (3, "TTACG--", "--ACGCC")


def test_candidats_du_semi_global():
    assert SEMI_MAIN.candidats(0, 2) == {ZERO: (0, 0, 0)} == SEMI_MAIN.candidats(2, 0)
    assert SEMI_MAIN.candidats(1, 1) == {DIAGONALE: (0, -1, -1), HAUT: (0, -1, -1),
                                         GAUCHE: (0, -1, -1)}
    assert SEMI_MAIN.origines(1, 1) == [DIAGONALE, HAUT, GAUCHE]


def test_deux_chemins_a_la_main():
    # A contre AA : le A unique s'aligne avec le premier ou avec le second, score 1 - 1 = 0
    r = Probleme("A", "AA").chemins_optimaux()
    assert r.total == 2
    assert {Probleme("A", "AA").alignement(c) for c in r.liste} == {("A-", "AA"), ("-A", "AA")}


def test_limite_de_chemins():
    # AAA contre AAAAAA : choisir quelles 3 lettres de B sont appariées, C(6, 3) = 20
    p = Probleme("AAA", "AAAAAA")
    r = p.chemins_optimaux(limite=5)
    assert (len(r.liste), r.total) == (5, 20)
    assert r.liste[0] == p.resultat["chemin"]
    # compté sans être parcouru : C(40, 20) chemins
    assert Probleme("A" * 20, "A" * 40).nombre_chemins == 137846528820


def test_local_sans_score_positif():
    p = Probleme("A", "C", LOCAL)
    assert p.chemins_optimaux() == ([], 0)
    assert (p.resultat["score"], p.resultat["ligne_a"]) == (0, "")
    assert Probleme("A", "ACA", LOCAL).departs == [(3, 1), (1, 1)]


def test_mode_inconnu():
    with pytest.raises(ValueError, match="semi-global"):
        matrice_pd("A", "A", "semi")
    assert GLOBAL in MODES
