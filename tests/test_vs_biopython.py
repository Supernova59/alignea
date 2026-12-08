"""Justesse des alignements.

core.alignement s'appuie lui-même sur Bio.Align.PairwiseAligner : le comparer à Biopython
ne vérifie que le réglage des paramètres. On ajoute donc deux contrôles indépendants :
- gotoh() : programmation dynamique à gaps affines écrite ici, sans Biopython ;
- rescorer() : le score recalculé colonne par colonne sur l'alignement renvoyé.
core.pd (matrice du cours) est, lui, une vraie implémentation maison : comparé à Biopython.

On compare les scores, jamais l'alignement exact (ex-aequo possibles).
Convention : `ouverture` est le coût du PREMIER résidu du gap (première extension incluse) ;
un gap de longueur L coûte ouverture + (L - 1) × extension."""
import random
from itertools import combinations
from pathlib import Path

import pytest
from Bio.Align import PairwiseAligner, substitution_matrices

from core.alignement import aligner_complet, type_sequence
from core.fasta import lire_fasta
from core.pd import matrice_pd

MODES = ("global", "local", "semi-global")
EXEMPLES = Path(__file__).resolve().parent.parent / "exemples"
BLOSUM62 = substitution_matrices.load("BLOSUM62")
ADN = dict(match=1, mismatch=-1, ouverture=-2, extension=-1, matrice=None)
COURS = dict(match=5, mismatch=-4, ouverture=-10, extension=-0.5, matrice=None)
PROTEINE = dict(match=1, mismatch=-1, ouverture=-10, extension=-1, matrice="BLOSUM62")
INF = float("inf")


def substitution(x, y, p):
    if p["matrice"]:
        return float(BLOSUM62[x, y])
    return p["match"] if x == y else p["mismatch"]


def gotoh(a, b, mode, p):
    """Score optimal (M : paire, X : résidu de A face à un gap, Y : l'inverse)."""
    n, m = len(a), len(b)
    libre, local = mode == "semi-global", mode == "local"

    def cout(longueur_deja, au_bord):
        if libre and au_bord:
            return 0
        return p["extension"] if longueur_deja else p["ouverture"]
    M = [[-INF] * (m + 1) for _ in range(n + 1)]
    X = [[-INF] * (m + 1) for _ in range(n + 1)]
    Y = [[-INF] * (m + 1) for _ in range(n + 1)]
    M[0][0] = 0
    meilleur_local = 0
    for i in range(n + 1):
        for j in range(m + 1):
            if i and j:
                avant = max(M[i-1][j-1], X[i-1][j-1], Y[i-1][j-1])
                if local:
                    avant = max(avant, 0)
                M[i][j] = avant + substitution(a[i-1], b[j-1], p)
            if i:       # gap dans B ; gratuit en semi-global avant ou après tout B
                bord = j in (0, m)
                X[i][j] = max(max(M[i-1][j], Y[i-1][j]) + cout(False, bord),
                              X[i-1][j] + cout(True, bord))
            if j:
                bord = i in (0, n)
                Y[i][j] = max(max(M[i][j-1], X[i][j-1]) + cout(False, bord),
                              Y[i][j-1] + cout(True, bord))
            meilleur_local = max(meilleur_local, M[i][j])
    return meilleur_local if local else max(M[n][m], X[n][m], Y[n][m])


def biopython(a, b, mode, p):
    al = PairwiseAligner()
    al.mode = "local" if mode == "local" else "global"
    if p["matrice"]:
        al.substitution_matrix = substitution_matrices.load(p["matrice"])
    else:
        al.match_score, al.mismatch_score = p["match"], p["mismatch"]
    al.open_gap_score, al.extend_gap_score = p["ouverture"], p["extension"]
    if mode == "semi-global":
        al.end_gap_score = 0
    return al.score(a, b)


def rescorer(la, lb, mode, p):
    """Score d'un alignement donné, colonne par colonne."""
    na, nb = len(la.replace("-", "")), len(lb.replace("-", ""))
    total = i = j = 0
    precedent = None
    for x, y in zip(la, lb):
        assert not x == y == "-", "colonne vide"
        if x != "-" and y != "-":
            total += substitution(x, y, p)
            i, j, precedent = i + 1, j + 1, None
            continue
        cote = "B" if y == "-" else "A"
        bord = j in (0, nb) if cote == "B" else i in (0, na)
        if not (mode == "semi-global" and bord):
            total += p["extension"] if precedent == cote else p["ouverture"]
        i, j, precedent = i + (cote == "B"), j + (cote == "A"), cote
    return total


def controler(a, b, mode, p):
    score, la, lb, (da, fa), (db, fb) = aligner_complet(a, b, mode, **p)
    assert score == pytest.approx(gotoh(a, b, mode, p)), "score non optimal"
    assert len(la) == len(lb)
    assert la.replace("-", "") == a[da:fa] and lb.replace("-", "") == b[db:fb]
    if mode != "local":
        assert (da, fa, db, fb) == (0, len(a), 0, len(b))
    assert rescorer(la, lb, mode, p) == pytest.approx(score), "score annoncé ≠ alignement"
    return score


def bareme(a, b):
    return PROTEINE if "proteine" in (type_sequence(a), type_sequence(b)) else ADN


# ---------------------------------------------------------------- séquences d'exemples/
def _exemples():
    seqs = {}
    for f in sorted(EXEMPLES.glob("*.fasta")):
        if f.stem != "contigs":
            for ident, seq in lire_fasta(f):
                seqs.setdefault(f"{f.stem}:{ident}", seq.upper())
    return seqs


PAIRES = [pytest.param(a, b, id=f"{na}-{nb}") for (na, a), (nb, b)
          in combinations(_exemples().items(), 2) if type_sequence(a) == type_sequence(b)]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("a, b", PAIRES)
def test_exemples(a, b, mode):
    p = bareme(a, b)
    assert controler(a, b, mode, p) == pytest.approx(biopython(a, b, mode, p))


# ---------------------------------------------------------------- paires aléatoires
def _aleatoires(n=50, graine=20261208):
    rng = random.Random(graine)
    for k in range(n):
        alphabet, p = (("ACGT", (ADN, COURS)[k // 2 % 2]) if k % 2 == 0
                       else ("ACDEFGHIKLMNPQRSTVWY", PROTEINE))
        a = "".join(rng.choices(alphabet, k=rng.randint(1, 60)))
        if k % 3:               # une fois sur trois sans parenté, sinon B dérive de A
            b = "".join(c for x in a for c in rng.choices(
                [x, rng.choice(alphabet), "", x + rng.choice(alphabet)], [80, 10, 5, 5])) or "A"
        else:
            b = "".join(rng.choices(alphabet, k=rng.randint(1, 60)))
        yield pytest.param(a, b, p, id=f"{k}-{'adn' if k % 2 == 0 else 'prot'}")


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("a, b, p", list(_aleatoires()))
def test_aleatoires(a, b, p, mode):
    assert controler(a, b, mode, p) == pytest.approx(biopython(a, b, mode, p))


# ---------------------------------------------------------------- cas limites
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("a, b, p", [
    pytest.param("A", "A", ADN, id="1-identique"),
    pytest.param("A", "C", ADN, id="1-different"),
    pytest.param("A", "ACGT", ADN, id="1-contre-4"),
    pytest.param("W", "W", PROTEINE, id="1-prot"),
    pytest.param("W", "P", PROTEINE, id="1-prot-different"),
    pytest.param("ACGTACGT", "ACGTACGT", ADN, id="identiques"),
    pytest.param("MKVLAAGIVG", "MKVLAAGIVG", PROTEINE, id="identiques-prot"),
    pytest.param("AAAA", "TTTT", ADN, id="sans-similarite"),
    pytest.param("WWWW", "PPPP", PROTEINE, id="sans-similarite-prot"),
    # mismatch plus cher que deux gaps : aucun résidu apparié
    pytest.param("AAAA", "TTTT", dict(ADN, mismatch=-20), id="que-des-gaps"),
    pytest.param("AACCGGTT", "AATT", ADN, id="un-gap-de-4"),
])
def test_cas_limites(a, b, p, mode):
    assert controler(a, b, mode, p) == pytest.approx(biopython(a, b, mode, p))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("a, b", [("", "ACGT"), ("ACGT", ""), ("", "")])
def test_sequence_vide(a, b, mode):
    # Biopython refuse les séquences vides : seul l'oracle indépendant s'applique
    controler(a, b, mode, ADN)


def test_convention_ouverture_inclut_la_premiere_extension():
    for longueur in (1, 2, 5):
        a, b = "ACGT" + "G" * longueur + "ACGT", "ACGTACGT"
        p = dict(match=100, mismatch=-100, ouverture=-10, extension=-1, matrice=None)
        assert aligner_complet(a, b, "global", **p)[0] == 800 - 10 - (longueur - 1)


@pytest.mark.parametrize("mode", MODES)
def test_residu_absent_de_la_matrice(mode):
    """Sélénocystéine (U) : absente de BLOSUM62. Biopython refuse ; ne pas annoncer en
    silence un score nul sur deux protéines identiques."""
    with pytest.raises(ValueError):
        biopython("MKVUCLAAG", "MKVUCLAAG", mode, PROTEINE)
    with pytest.raises(ValueError, match="U"):
        aligner_complet("MKVUCLAAG", "MKVUCLAAG", mode, **PROTEINE)


# ---------------------------------------------------------------- matrice du cours (core.pd)
@pytest.mark.parametrize("mode", ("global", "local"))
@pytest.mark.parametrize("a, b, p", [x for x in _aleatoires() if x.id.endswith("adn")])
def test_pd_du_cours(a, b, p, mode):
    p = dict(match=2, mismatch=-1, ouverture=-2, extension=-2, matrice=None)
    r = matrice_pd(a, b, mode, match=2, mismatch=-1, indel=-2)
    assert r["score"] == pytest.approx(biopython(a, b, mode, p))
    assert rescorer(r["ligne_a"], r["ligne_b"], mode, p) == r["score"]
