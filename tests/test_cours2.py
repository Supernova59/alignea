"""Exercices des cours : programmation dynamique, E-value, barèmes, choix de matrice."""
import math
import pytest
from core.comparaison import comparer
from core.pd import matrice_pd
from core.stats import (bareme_adn, bits_pour_evalue, choisir_matrice, evalue,
                        pourcentage_similarite, pvalue)


def test_needleman_wunsch_exemple_du_cours():
    r = matrice_pd("ATT", "TTC")
    assert r["matrice"] == [[0, -1, -2, -3], [-1, -1, 0, -1], [-2, -2, 0, 1], [-3, -3, -1, 0]]
    assert (r["ligne_a"], r["ligne_b"], r["score"]) == ("ATT-", "-TTC", 0)


def test_needleman_wunsch_second_exemple():
    r = matrice_pd("ATCGGAG", "ATGGCAA")
    assert r["matrice"][1] == [-1, 1, 0, -1, -2, -3, -4, -5]
    assert (r["ligne_a"], r["ligne_b"]) == ("ATCGG-AG", "AT-GGCAA")


def test_smith_waterman_exemple_du_cours():
    r = matrice_pd("ACCGTGA", "GTGAATA", mode="local")
    assert (r["ligne_a"], r["ligne_b"], r["score"]) == ("GTGA", "GTGA", 4)
    assert r["matrice"][4] == [0, 1, 0, 0, 0, 0, 2, 4]


def test_pd_mode_invalide():
    with pytest.raises(ValueError):
        matrice_pd("A", "A", mode="semi")


def test_evalue_et_bits_exercice_blast():
    assert round(bits_pour_evalue(0.05, 250, 50_000_000)) == 38
    assert evalue(38, 250, 50_000_000) < 0.05
    base = evalue(40, 250, 50_000_000)
    assert evalue(40, 500, 50_000_000) > base          # requête plus longue : E augmente
    assert evalue(40, 250, 25_000_000) < base          # banque deux fois plus petite : E diminue
    assert evalue(45, 250, 50_000_000) < base          # score plus élevé : E diminue
    with pytest.raises(ValueError):
        bits_pour_evalue(0, 10, 10)


def test_pvalue():
    assert pvalue(1e-5) == pytest.approx(1e-5, rel=1e-4)
    assert pvalue(10) == pytest.approx(0.99995, abs=1e-5)


def test_bareme_adn_log_odds_du_cours():
    match, mismatch = bareme_adn(0.75)
    assert match == pytest.approx(1.585, abs=1e-3) and mismatch == pytest.approx(-1.585, abs=1e-3)
    assert bareme_adn(0.95)[0] > bareme_adn(0.60)[0]
    for mauvais in (0.25, 1.0, 0.1):
        with pytest.raises(ValueError):
            bareme_adn(mauvais)


def test_choisir_matrice():
    """Cours, PDF 03 (Scoring matrices), p. 20 : la matrice dont l'indice est le plus proche du % d'identité."""
    assert [choisir_matrice(x) for x in (95, 70, 55, 30)] == [
        "BLOSUM80", "BLOSUM62", "BLOSUM62", "BLOSUM45"]
    # milieux : (45 + 62) / 2 = 53,5 et (62 + 80) / 2 = 71 ; à égale distance, BLOSUM62 (choix de l'appli)
    assert [choisir_matrice(x) for x in (0, 53, 53.5, 54, 71, 71.5, 100)] == [
        "BLOSUM45", "BLOSUM45", "BLOSUM62", "BLOSUM62", "BLOSUM62", "BLOSUM80", "BLOSUM80"]


def test_similarite():
    assert pourcentage_similarite("AIL", "AVL") == 100.0     # I/V : score positif
    assert pourcentage_similarite("A-L", "AVL") == pytest.approx(200 / 3)
    assert pourcentage_similarite("", "") == 0.0


def test_comparer_matrice_auto():
    """Cas de TP, valeurs calculées (absentes des PDF du cours)."""
    seqs = {"p1": "HEAGAWGHEE", "p2": "PAWHEAE"}
    defaut = comparer(seqs, mode="local")[0]
    auto = comparer(seqs, mode="local", matrice_auto=True)[0]
    assert defaut["score"] == 18.0 and "BLOSUM62" in defaut["bareme"]
    assert "BLOSUM80" in auto["bareme"] and auto["score"] != defaut["score"]
    assert comparer({"a": "ACGT", "b": "ACGT"})[0]["similarite"] is None


def test_score_en_bits():
    from core.stats import score_en_bits
    # λ = ln 2, K = 1 : le score brut est déjà en bits
    assert score_en_bits(40, lam=math.log(2), k=1) == pytest.approx(40)
    # BLOSUM62 11/1 : S = 100 -> (26,7 + 3,194) / 0,693 ≈ 43,13 bits
    assert score_en_bits(100) == pytest.approx(43.13, abs=0.01)
    with pytest.raises(ValueError):
        score_en_bits(10, k=0)
