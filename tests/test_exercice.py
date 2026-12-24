"""Exercice : les corrections sont comparées à l'énumération exhaustive de test_pd.py (tous les
alignements de courtes séquences, notés colonne par colonne) et à des cas posés à la main."""
import json
import random

import pytest

from core.exercice import (CHEMIN, GRAINE_MAX, MATRICE, NIVEAUX, PARTIES, REPONSE, Exercice,
                           corriger_alignement, corriger_chemin, corriger_score, generer)
from core.pd import GLOBAL, LOCAL, MODES, SEMI, Probleme
from core.pedagogie import FAUX, JUSTE, REPORT
from test_pd import _problemes, optimaux, tous_alignements

#        –   A   G
#   –    0  -1  -2        une seule solution : AG / AC, score 0
#   A   -1   1   0
#   C   -2   0   0        (0 par la diagonale : 1 - 1 ; par le haut ou la gauche : 0 - 1 = -1)
P = Probleme("AG", "AC")


def chemin_de(la, lb):
    """Cases traversées par un alignement complet, depuis (0, 0)."""
    i = j = 0
    cases = [(0, 0)]
    for x, y in zip(la, lb):
        i, j = i + (y != "-"), j + (x != "-")
        cases.append((i, j))
    return cases


# ------------------------------------------------ chemin et alignement
def test_un_chemin_global_est_accepte_si_et_seulement_s_il_est_optimal():
    h = random.Random(0)
    for p in _problemes(21, 60, 4):
        p = Probleme(p.a, p.b, GLOBAL, p.match, p.mismatch, p.indel)
        _, bons = optimaux(p)
        for la, lb in tous_alignements(p.a, p.b):
            cases = chemin_de(la, lb)
            h.shuffle(cases)                    # l'ordre des clics ne compte pas
            r = corriger_chemin(p, cases)
            assert r.juste == ((la, lb) in bons), (p, la, lb, r.texte)
            assert r.juste or r.case in cases


def test_tous_les_chemins_optimaux_sont_acceptes():
    for p in _problemes(22, 90, 7):
        for chemin in p.chemins_optimaux(30).liste:
            assert corriger_chemin(p, chemin).juste, (p, chemin)
            assert corriger_alignement(p, *p.alignement(chemin)).juste


def test_un_alignement_est_accepte_si_et_seulement_s_il_est_optimal():
    for p in _problemes(23, 60, 4):
        if p.mode == LOCAL:
            continue
        _, bons = optimaux(p)
        for la, lb in tous_alignements(p.a, p.b):
            assert corriger_alignement(p, la, lb).juste == ((la, lb) in bons), (p, la, lb)


@pytest.mark.parametrize("cases, extrait", [
    ([], "Aucune case"),
    ([(1, 1), (0, 0)], "ne part pas de la bonne case"),
    ([(2, 2), (0, 0)], "coupé"),
    ([(2, 2), (1, 2), (0, 1), (0, 0)], "ne vient pas du haut"),
    ([(2, 2), (1, 1)], "s'arrête trop tôt"),
])
def test_chemin_faux_explique(cases, extrait):
    r = corriger_chemin(P, cases)
    assert not r.juste and extrait in r.texte


def test_semi_global_longer_le_bord_est_gratuit():
    # TTACG / ACGCC : départ (3, 5), arrivée (0, 2) ; on accepte aussi le tracé d'un coin à l'autre
    p = Probleme("TTACG", "ACGCC", SEMI)
    coeur = [(3, 5), (2, 4), (1, 3), (0, 2)]
    assert corriger_chemin(p, coeur).juste
    assert corriger_chemin(p, [(5, 5), (4, 5)] + coeur + [(0, 1), (0, 0)]).juste
    assert not corriger_chemin(p, coeur[:-1]).juste
    assert not corriger_chemin(p, [(5, 5), (4, 4)] + coeur).juste


def test_local_le_zero_final_est_facultatif():
    # CAG / TAG : AG contre AG, score 2 ; le chemin complet se termine en (1, 1), qui vaut 0
    p = Probleme("CAG", "TAG", LOCAL)
    assert corriger_chemin(p, [(3, 3), (2, 2), (1, 1)]).juste
    assert corriger_chemin(p, [(3, 3), (2, 2)]).juste
    assert not corriger_chemin(p, [(3, 3)]).juste
    assert "premier 0" in corriger_chemin(p, [(3, 3), (2, 2), (1, 1), (0, 0)]).texte
    assert "premier 0" in corriger_chemin(Probleme("CA", "A", LOCAL), [(1, 2), (0, 1), (0, 0)]).texte


def test_local_sans_alignement():
    p = Probleme("A", "C", LOCAL)
    assert corriger_chemin(p, []).juste and not corriger_chemin(p, [(1, 1)]).juste
    assert corriger_alignement(p, "", "").juste and not corriger_alignement(p, "A", "C").juste
    assert corriger_score(p, 0).juste


@pytest.mark.parametrize("p, la, lb, extrait", [
    (P, "", "", "deux lignes"),
    (P, "AG", "AC-", "même longueur"),
    (P, "AG-", "AC-", "deux tirets"),
    (P, "A", "A", "toute la séquence A"),
    (P, "AG-", "A-C", "un autre fait mieux"),       # 1 - 1 - 1 = -1 au lieu de 0
    (Probleme("CAG", "TAG", LOCAL), "GA", "AG", "n'est pas un morceau"),
    (Probleme("ACG", "CG", SEMI), "CG", "CG", "qui dépassent"),
])
def test_alignement_faux_explique(p, la, lb, extrait):
    r = corriger_alignement(p, la, lb)
    assert not r.juste and extrait in r.texte


def test_saisie_tolerante():
    assert corriger_alignement(P, " a g", "a c ").juste
    # A contre AA : les deux placements du gap, avec deux sortes de tirets
    q = Probleme("A", "AA")
    assert corriger_alignement(q, "A–", "AA").juste and corriger_alignement(q, "_a", "aa").juste


def test_score():
    assert corriger_score(P, 0).juste
    assert "comme en local" in corriger_score(P, 1).texte
    # CAG / TAGT en local : AG vaut 2, la dernière case 1
    q = Probleme("CAG", "TAGT", LOCAL)
    assert corriger_score(q, 2).juste and "comme en global" in corriger_score(q, 1).texte


# ------------------------------------------------ tirage
def test_tirage_reproductible_et_faisable():
    for nom, niveau in NIVEAUX.items():
        tires = [generer(nom, g) for g in range(200)]
        assert tires == [generer(nom, g) for g in range(200)]
        assert len(set(tires)) > 20
        for p in tires:
            assert len(p.a) in niveau.longueurs and p.mode in niveau.modes and p.a != p.b
            assert (p.match, p.mismatch, p.indel) in niveau.baremes and p.nombre_chemins
    assert {generer("avancé", g).mode for g in range(50)} == set(MODES)
    assert GRAINE_MAX > 200


# ------------------------------------------------ copie, indices, bilan
def _justes(p):
    return {c: p.matrice[c[0]][c[1]] for c in p.cases()}


def test_parcours_sans_faute():
    e = Exercice(P, "débutant", 1)
    for case, v in {(0, 1): -1, (0, 2): -2, (1, 0): -1, (1, 1): 1, (1, 2): 0,
                    (2, 0): -2, (2, 1): 0, (2, 2): 0}.items():      # matrice posée plus haut
        e.ecrire(case, v)
    assert set(e.verifier_matrice().values()) == {JUSTE}
    for case in ((2, 2), (1, 1), (0, 0)):
        e.marquer(case)
    assert e.verifier_chemin().juste and "seul chemin" in corriger_chemin(P, e.chemin).texte
    e.repondre(0, "AG", "AC")
    assert all(r.juste for r in e.verifier_reponse()) and e.termine
    texte = "\n".join(e.bilan())
    assert "8 cases sur 8 justes" in texte and "aucune" in texte and "Rien à revoir" in texte


def test_bilan_apres_des_erreurs():
    e = Exercice(P)
    # erreur de calcul en (0, 2), report en (1, 2) : max(-1-1, 5-1, 1-1) = 4
    for case, v in {**_justes(P), (0, 2): 5, (1, 2): 4}.items():
        e.ecrire(case, v)
    etats = e.verifier_matrice()
    assert etats[0, 2] == FAUX and etats[1, 2] == REPORT and MATRICE not in e.reussies
    e.ecrire((0, 2), -2)
    e.ecrire((1, 2), 0)
    assert (0, 2) not in e.etats()              # plus de correction affichée après une modification
    e.verifier_matrice()
    assert MATRICE in e.reussies
    texte = "\n".join(e.bilan())
    assert "6 cases sur 8 justes" in texte and "1 erreur de calcul, 1 report" in texte
    assert "initialisation" in texte and "Chemin : pas encore réussi" in texte


def test_indices_progressifs():
    e = Exercice(P)
    premier = e.indice((1, 1))
    assert "1 sur 3" in premier and "=" not in premier
    assert "remplis d'abord" in e.indice((1, 1)) and e.indices[1, 1] == 1
    e.ecrire((0, 1), -1)
    e.ecrire((1, 0), -1)
    deuxieme, troisieme = e.indice((1, 1)), e.indice((1, 1))
    assert "2 sur 3" in deuxieme and deuxieme.count("= ?") == 3
    assert "3 sur 3" in troisieme and "= 1 " in troisieme
    assert "2 sur 2" in (e.indice((0, 2)), e.indice((0, 2)))[1]


def test_solutions_et_corrections_comptees():
    e = Exercice(P)
    e.ecrire((0, 1), -1)
    e.corriger_case((0, 2))
    e.montrer_solution(MATRICE)
    assert e.valeurs == _justes(P) and (0, 1) not in e.donnees and len(e.donnees) == 7
    e.montrer_solution(CHEMIN)
    e.montrer_solution(REPONSE)
    assert e.termine and e.solutions == set(PARTIES)
    assert corriger_chemin(P, e.chemin).juste and all(r.juste for r in e.verifier_reponse())
    texte = "\n".join(e.bilan())
    assert "7 cases données" in texte and "solution affichée" in texte and "Rien à revoir" not in texte


# ------------------------------------------------ enregistrement
def test_aller_retour_json():
    e = Exercice(P, "avancé", 12)
    e.ecrire((0, 1), 3)
    e.verifier_matrice()
    e.indice((1, 1))
    e.corriger_case((0, 2))
    e.marquer((2, 2))
    e.repondre(4, "AG", "A-")
    e.verifier_chemin()
    copie = Exercice.depuis_dict(json.loads(json.dumps(e.vers_dict())))
    assert vars(copie) == vars(e)


@pytest.mark.parametrize("champ, valeur", [
    ("a", 3), ("a", ""), ("a", "A" * 13), ("mode", "x"), ("mode", []), ("match", -1), ("indel", 1), ("indel", True),
    ("niveau", "expert"), ("niveau", []), ("graine", -1), ("valeurs", [[9, 9, 1]]), ("valeurs", [[0, 0, 1]]),
    ("valeurs", [[0, 1, "1"]]), ("valeurs", 3), ("chemin", [[0]]), ("chemin", [["0", 1]]), ("score", "1"),
    ("ligne_a", None), ("essais", {"matrice": "x"}), ("reussies", ["tout"]), ("reussies", [[]]),
    ("indices", [[0, 1, 7]]), ("premieres", [[0, 1, "bof"]])])
def test_contenu_invalide(champ, valeur):
    with pytest.raises(ValueError):
        Exercice.depuis_dict({**Exercice(P).vers_dict(), champ: valeur})
