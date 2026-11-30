import math

import numpy as np
import pytest

from core.phylo import (annoter, bootstrap, clades, distances_arbre, feuilles, jukes_cantor,
                        matrice_distances, neighbor_joining, p_distance, upgma, vers_newick)

# Exemple UPGMA classique (5S rRNA, Wikipédia « UPGMA ») : résultat connu
# ((((a:8.5,b:8.5):2.5,e:11):5.5,(c:14,d:14):2.5)
NOMS5 = list("abcde")
UPGMA5 = [[0, 17, 21, 31, 23],
          [17, 0, 30, 34, 21],
          [21, 30, 0, 28, 39],
          [31, 34, 28, 0, 43],
          [23, 21, 39, 43, 0]]
# Exemple NJ classique (Wikipédia « Neighbor joining ») : matrice additive,
# branches a:2, b:3, c:4, d:2, e:1, internes 3 et 2
NJ5 = [[0, 5, 9, 9, 8],
       [5, 0, 10, 10, 9],
       [9, 10, 0, 8, 7],
       [9, 10, 8, 0, 3],
       [8, 9, 7, 3, 0]]
# 4 taxons, arbre additif ((A:2,B:1):4,(C:1,D:2))
NOMS4 = list("ABCD")
ADD4 = [[0, 3, 7, 8],
        [3, 0, 6, 7],
        [7, 6, 0, 3],
        [8, 7, 3, 0]]


def _longueurs_feuilles(arbre, acc=None):
    acc = {} if acc is None else acc
    for enfant, l in arbre["enfants"]:
        if not enfant["enfants"]:
            acc[enfant["nom"]] = l
        else:
            _longueurs_feuilles(enfant, acc)
    return acc


# ---------------------------------------------------------------- distances
def test_p_distance():
    assert p_distance("ACGTACGTAC", "ACGTACGTAA") == pytest.approx(0.1)
    assert p_distance("AC-T", "ACGA") == pytest.approx(1 / 3)     # colonne avec gap ignorée
    with pytest.raises(ValueError):
        p_distance("ACG", "AC")
    with pytest.raises(ValueError):
        p_distance("A-", "-C")


def test_jukes_cantor():
    assert jukes_cantor(0) == 0
    assert jukes_cantor(0.1) == pytest.approx(-0.75 * math.log(1 - 0.4 / 3))
    assert jukes_cantor(0.1) == pytest.approx(0.107326, abs=1e-6)
    with pytest.raises(ValueError, match="saturation"):
        jukes_cantor(0.75)


def test_matrice_distances_alignees():
    noms, m = matrice_distances({"x": "ACGTACGTAC", "y": "ACGTACGTAA", "z": "TCGTACGAAA"},
                                alignees=True)
    assert noms == ["x", "y", "z"]
    assert np.allclose(m, [[0, 0.1, 0.3], [0.1, 0, 0.2], [0.3, 0.2, 0]])
    _, jc = matrice_distances([("x", "ACGTACGTAC"), ("y", "ACGTACGTAA")],
                              jukes_cantor_adn=True, alignees=True)
    assert jc[0, 1] == pytest.approx(jukes_cantor(0.1))


def test_matrice_distances_aligne_les_paires():
    # longueurs différentes : alignement global, les colonnes avec gap sont ignorées
    _, m = matrice_distances({"p": "MSHYIELTEENF", "q": "MSHYIELTEENFESTIKK"})
    assert m[0, 1] == 0
    _, m = matrice_distances({"a": "ACGTACGTACGT", "b": "ACGTTCGTACGTAAA"})
    assert m[0, 1] == pytest.approx(1 / 12)


def test_matrice_distances_erreurs():
    with pytest.raises(ValueError, match="au moins 2"):
        matrice_distances({"a": "ACGT"})
    with pytest.raises(ValueError, match="double"):
        matrice_distances([("a", "ACGT"), ("a", "ACGA")])
    with pytest.raises(ValueError, match="ADN"):
        matrice_distances({"p": "MSHYIELTEE", "q": "MSHYIELTEA"}, jukes_cantor_adn=True)
    with pytest.raises(ValueError, match="longueurs"):
        matrice_distances({"a": "ACGT", "b": "ACG"}, alignees=True)
    with pytest.raises(ValueError, match="saturation"):
        matrice_distances({"a": "AAAA", "b": "CCCC"}, jukes_cantor_adn=True, alignees=True)


# ---------------------------------------------------------------- UPGMA
def test_upgma_exemple_connu():
    arbre = upgma(NOMS5, UPGMA5)
    assert vers_newick(arbre) == "((e:11,(a:8.5,b:8.5):2.5):5.5,(c:14,d:14):2.5);"
    assert _longueurs_feuilles(arbre) == {"a": 8.5, "b": 8.5, "e": 11, "c": 14, "d": 14}
    d = distances_arbre(arbre)
    # ultramétrique : toute feuille est à 16,5 de la racine
    assert d[("a", "c")] == d[("e", "d")] == 33
    assert d[("a", "b")] == 17 and d[("a", "e")] == 22 and d[("c", "d")] == 28


def test_upgma_quatre_taxons():
    assert vers_newick(upgma(NOMS4, ADD4)) == "((A:1.5,B:1.5):2,(C:1.5,D:1.5):2);"


# ---------------------------------------------------------------- neighbor-joining
def test_nj_exemple_connu():
    arbre = neighbor_joining(NOMS5, NJ5)
    assert vers_newick(arbre) == "(d:2,e:1,(c:4,(a:2,b:3):3):2);"
    assert _longueurs_feuilles(arbre) == {"a": 2, "b": 3, "c": 4, "d": 2, "e": 1}
    assert len(arbre["enfants"]) == 3                       # non raciné
    d = distances_arbre(arbre)                              # matrice additive : retrouvée
    for i in range(5):
        for j in range(i + 1, 5):
            assert d[(NOMS5[i], NOMS5[j])] == pytest.approx(NJ5[i][j])


def test_nj_quatre_taxons():
    arbre = neighbor_joining(NOMS4, ADD4)
    assert vers_newick(arbre) == "(C:1,D:2,(A:2,B:1):4);"
    d = distances_arbre(arbre)
    assert all(d[(NOMS4[i], NOMS4[j])] == pytest.approx(ADD4[i][j])
               for i in range(4) for j in range(i + 1, 4))


def test_deux_et_trois_taxons():
    assert vers_newick(neighbor_joining(["x", "y"], [[0, 4], [4, 0]])) == "(x:2,y:2);"
    assert vers_newick(upgma(["x", "y"], [[0, 4], [4, 0]])) == "(x:2,y:2);"
    m3 = [[0, 3, 4], [3, 0, 5], [4, 5, 0]]
    assert vers_newick(neighbor_joining(list("xyz"), m3)) == "(x:1,y:2,z:3);"


def test_matrice_invalide():
    for m in ([[0, 1], [2, 0]], [[1, 1], [1, 0]], [[0, -1], [-1, 0]], [[0]]):
        with pytest.raises(ValueError):
            upgma(["a", "b"], m)
    with pytest.raises(ValueError):
        neighbor_joining(["a", "a"], [[0, 1], [1, 0]])


# ---------------------------------------------------------------- utilitaires
def test_vers_newick_noms_speciaux():
    arbre = {"nom": None, "enfants": [({"nom": "Homo sapiens", "enfants": []}, 0.1),
                                      ({"nom": "l'autre", "enfants": []}, -0.0)]}
    assert vers_newick(arbre) == "('Homo sapiens':0.1,'l''autre':0);"


def test_feuilles_et_chaine_complete():
    noms, m = matrice_distances({"s1": "ACGTACGTAC", "s2": "ACGTACGTAA",
                                 "s3": "TCGTACGAAA", "s4": "TCGTACGAAT"}, alignees=True)
    arbre = upgma(noms, m)
    assert sorted(feuilles(arbre)) == noms
    # d(s1,s2) = d(s3,s4) = 0,1 ; moyenne entre groupes (0,3+0,3+0,2+0,3)/4 = 0,275
    # → racine à 0,1375, branches internes 0,1375 - 0,05 = 0,0875
    assert vers_newick(arbre) == "((s1:0.05,s2:0.05):0.0875,(s3:0.05,s4:0.05):0.0875);"


# ---------------------------------------------------------------- bootstrap
# deux paires nettement séparées : chaque colonne oppose {s1,s2} à {s3,s4},
# les différences internes sont rares → toute répétition retrouve les deux paires
DEUX_PAIRES = {"s1": "AAAAAAAAAAAAAAAAAAAA", "s2": "AAAAAAAAAAAAAAAAAAAG",
               "s3": "CCCCCCCCCCCCCCCCCCCC", "s4": "CCCCCCCCCCCCCCCCCCTC"}
# signal en conflit : 12 colonnes pour s1+s2 | s3+s4, 8 pour s1+s3 | s2+s4, 10 constantes
_COLONNES = ["AACC"] * 12 + ["ACAC"] * 8 + ["AAAA"] * 10
CONFLIT = {f"s{i + 1}": "".join(c[i] for c in _COLONNES) for i in range(4)}
S12, S34 = frozenset({"s1", "s2"}), frozenset({"s3", "s4"})


def test_bootstrap_resultat_certain_upgma():
    supports = bootstrap(DEUX_PAIRES, "upgma", repetitions=100, graine=1)
    assert supports == {S12: 100.0, S34: 100.0}
    noms, m = matrice_distances(DEUX_PAIRES, alignees=True)
    arbre = annoter(upgma(noms, m), supports)
    assert vers_newick(arbre) == "((s1:0.025,s2:0.025)100:0.475,(s3:0.025,s4:0.025)100:0.475);"


def test_bootstrap_resultat_certain_nj():
    # NJ non raciné : une seule bipartition non triviale ({s1,s2} | {s3,s4})
    supports = bootstrap(DEUX_PAIRES, neighbor_joining, repetitions=100, graine=1)
    assert supports == {S12: 100.0}
    noms, m = matrice_distances(DEUX_PAIRES, alignees=True)
    assert vers_newick(annoter(neighbor_joining(noms, m), supports)) == \
        "(s3:0.025,s4:0.025,(s1:0.025,s2:0.025)100:0.95);"


def test_bootstrap_signal_en_conflit_et_graine():
    a = bootstrap(CONFLIT, "nj", repetitions=200, graine=7)
    assert a == bootstrap(CONFLIT, "nj", repetitions=200, graine=7)          # reproductible
    assert a == {S12: 91.5}                                                    # 12 colonnes contre 8
    assert bootstrap(CONFLIT, "nj", repetitions=200, graine=8)[S12] != 91.5   # autre tirage
    u = bootstrap(CONFLIT, "upgma", repetitions=200, graine=7)
    assert 50 < u[S12] < 100 and u[S12] == u[S34]


def test_bootstrap_erreurs():
    with pytest.raises(ValueError, match="longueurs"):
        bootstrap({"a": "ACGT", "b": "ACG", "c": "ACGT"}, "nj")
    with pytest.raises(ValueError, match="méthode"):
        bootstrap(DEUX_PAIRES, "maximum_vraisemblance")
    with pytest.raises(ValueError, match="répétition"):
        bootstrap(DEUX_PAIRES, "nj", repetitions=0)
    # a et b ne sont comparables que sur la colonne 1 : l'arbre de référence existe,
    # mais une répétition qui ne tire pas cette colonne échoue avec une erreur claire
    gaps = {"a": "A-C", "b": "AG-", "c": "AGC"}
    matrice_distances(gaps, alignees=True)
    with pytest.raises(ValueError, match=r"répétition \d+ : a / b : aucune colonne comparable"):
        bootstrap(gaps, "upgma", repetitions=50, graine=0)


def test_clades_raciné_ou_non():
    arbre = upgma(NOMS4, ADD4)                       # ((A,B),(C,D))
    assert clades(arbre) == {frozenset("AB"), frozenset("CD")}
    assert clades(arbre, raciné=False) == {frozenset("CD")}   # côté sans le premier taxon (A)
    assert clades(neighbor_joining(list("xyz"), [[0, 3, 4], [3, 0, 5], [4, 5, 0]]), False) == set()


def test_distances_vectorisees_comme_p_distance():
    aln = {"a": "AC-TGGA", "b": "ACGAG-A", "c": "TCGTGGC"}
    noms, m = matrice_distances(aln, alignees=True)
    for i in range(3):
        for j in range(3):
            if i != j:
                assert m[i, j] == pytest.approx(p_distance(aln[noms[i]], aln[noms[j]]))
