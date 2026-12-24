"""Valeurs lues dans les PDF du cours (numéro du PDF et page à chaque test), jamais tirées de l'appli."""
import pytest

from core.alignement import aligner_complet
from core.annotation import chercher_orfs, traduire
from core.dotplot import dotplot
from core.pd import matrice_pd
from core.stats import bits_pour_evalue


def score_sans_gap(a, b):
    """Score BLOSUM62 colonne par colonne : un gap coûte trop cher pour être choisi."""
    score, ligne_a, ligne_b, *_ = aligner_complet(a, b, "global", matrice="BLOSUM62", ouverture=-1000, extension=-1000)
    assert (ligne_a, ligne_b) == (a, b)
    return score


# ------------------------------------------------ PDF 02, comparaison de deux séquences
def test_dotplot_mots_de_3():
    """02, p. 9 (image) : A en colonnes, B en lignes ; positions des mots communs en base 0."""
    points = dotplot("ACTCGAGCTATCG", "ACTACGAGATATG", fenetre=3)
    assert {(int(i), int(j)) for i, j in zip(*points.nonzero())} == {(0, 0), (3, 4), (4, 5), (7, 1), (8, 9)}


def test_ta_ca():
    """02, p. 25 : le meilleur des alignements énumérés a un score de 0."""
    r = matrice_pd("TA", "CA")
    assert (r["ligne_a"], r["ligne_b"], r["score"]) == ("TA", "CA", 0)


def test_needleman_wunsch_matrice_entiere():
    """02, p. 36-37."""
    r = matrice_pd("ATCGGAG", "ATGGCAA")
    assert r["matrice"] == [
        [0, -1, -2, -3, -4, -5, -6, -7],
        [-1, 1, 0, -1, -2, -3, -4, -5],
        [-2, 0, 2, 1, 0, -1, -2, -3],
        [-3, -1, 1, 1, 2, 1, 0, -1],
        [-4, -2, 0, 0, 2, 3, 2, 1],
        [-5, -3, -1, 1, 1, 2, 2, 1],
        [-6, -4, -2, 0, 0, 1, 3, 2],
        [-7, -5, -3, -1, -1, 0, 2, 2]]
    assert (r["ligne_a"], r["ligne_b"], r["score"]) == ("ATCGG-AG", "AT-GGCAA", 2)


def test_smith_waterman_matrice_entiere():
    """02, p. 42-43."""
    r = matrice_pd("ACCGTGA", "GTGAATA", mode="local")
    assert r["matrice"] == [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 0, 1, 0],
        [0, 0, 0, 0, 0, 2, 1, 0],
        [0, 0, 0, 0, 1, 1, 3, 2],
        [0, 1, 0, 0, 0, 0, 2, 4],
        [0, 1, 0, 0, 0, 0, 1, 3],
        [0, 0, 0, 0, 0, 1, 0, 2],
        [0, 1, 0, 0, 0, 0, 0, 1]]
    assert (r["ligne_a"], r["ligne_b"], r["score"]) == ("GTGA", "GTGA", 4)


# ------------------------------------------------ PDF 04, BLAST
@pytest.mark.parametrize("mot, score", [("LEH", 17), ("LKH", 13), ("CEH", 12), ("QEH", 11), ("LFH", 9), ("LER", 9)])
def test_mots_voisins_de_leh(mot, score):
    """04, p. 12. LMP et SEH, sur la même page, ne sont pas repris : leurs scores ne sont pas ceux de BLOSUM62."""
    assert score_sans_gap("LEH", mot) == score


def test_scores_cumules_x_drop():
    """04, p. 18 : scores de l'extension seulement, l'appli n'a pas de fonction X-drop."""
    q, s = "YANCQEHKMGS", "DAPCQEHKRGW"
    assert [score_sans_gap(q[4:fin], s[4:fin]) for fin in range(5, 12)] == [5, 10, 18, 23, 22, 28, 25]
    # vers la gauche, à partir du mot QEH (18)
    assert [score_sans_gap(q[debut:7], s[debut:7]) for debut in (3, 2, 1, 0)] == [27, 25, 29, 26]


def test_bits_pour_une_e_value_de_0_01():
    """04, p. 26 : requête de 250, banque de 50 000 000."""
    assert round(bits_pour_evalue(0.01, 250, 50_000_000)) == 40


# ------------------------------------------------ PDF 05, annotation des gènes
@pytest.mark.parametrize("cadre, proteine", [
    (1, "KMRTGNAN*W"), (2, "KCVLVMQTNG"), (3, "NAYW*CKLM"),
    (-1, "SISLHYQYAF"), (-2, "PLVCITSTHF"), (-3, "H*FALPVRI")])
def test_six_cadres_de_lecture(cadre, proteine):
    """05, p. 20 (image)."""
    assert traduire("aaaatgcgtactggtaatgcaaactaatgga", cadre) == proteine


# entrée publique AB057417 (GenBank), Pseudoalteromonas sp.
AB057417 = (
    "aacgaaaagattaaaaatttatcattttttctcttggaattttttactctacccccatta"
    "atgaatgcaaattagaaaagcttttttctgtactgttcagaaactgttaggagaactaaa"
    "aaacatgaacattcgtcctttacaagatcgcgtaatcgttaaacgtctagaagaagaaac"
    "aaaatctgctggcggtattgtattaactggctctgcagctgaaaaatcaactcgcggaga"
    "agtagtagccgtaggtaatggtcgtattttagataacggtgacgttagagctttagaagt"
    "aaaagccggtgacactgtgttatttggctcatatgttgagaaaactgaaaagatcgaagg"
    "tcaagagtacctgatcatgcgtgaagacaacattttaggcattgtaggctaagcctactt"
    "ttcgtttaacacacatttaagaatttagagg")


def test_orf_ab057417():
    """05, p. 32 et 40 : 65..412 sur le brin +, 115 acides aminés et un stop."""
    assert ("+", 65, 412, 115) in [(o["brin"], o["debut"], o["fin"], o["longueur_aa"]) for o in chercher_orfs(AB057417)]
