"""Régions communes A/B/C : cas construits à la main, puis comparaison avec une force brute qui
applique la définition mot à mot (tous les segments de toutes les séquences)."""
import random
import time

import pytest

from core.rapport import vers_csv
from core.regions import (CATEGORIES, CLES, chevauchement, couverture, des_trois, fusionner, longueur_par_defaut,
                          positions, regions_communes, remarque, table_regions, texte_positions)


def resume(regions):
    return [(r["categorie"], r["mot"], *(r["positions"][k] for k in CLES)) for r in regions]


# ------------------------------------------------ cas construits à la main
def test_une_region_de_chaque_categorie():
    #   GATTACA dans les trois ; CCCC dans A et B ; TGTGT dans A et C ; AAGAA dans B et C
    a, b, c = "GATTACACCCCTGTGT", "AAGAAGATTACAACCCC", "TGTGTGATTACAAGAA"
    r = resume(regions_communes(a, b, c, 4))
    assert ("ABC", "GATTACA", [(1, 7)], [(6, 12)], [(6, 12)]) in r
    assert ("AC", "TGTGT", [(12, 16)], [], [(1, 5)]) in r
    # B et C : GATTACAA dépasse la région commune aux trois d'une lettre ; seule la fin est propre à deux
    assert ("BC", "ACAA", [], [(10, 13)], [(10, 13)]) in r
    assert ("BC", "AAGAA", [], [(1, 5)], [(12, 16)]) in r
    assert ("AB", "ACCCC", [(7, 11)], [(13, 17)], []) in r
    assert [x[0] for x in r] == sorted((x[0] for x in r), key=CATEGORIES.index)


def test_commun_a_deux_autour_d_un_mot_commun_aux_trois():
    # A = B = TTTTTGGGGGCCCCC ; C ne partage que GGGGG
    a = "TTTTTGGGGGCCCCC"
    assert resume(regions_communes(a, a, "AAGGGGGAA", 5)) == [
        ("ABC", "GGGGG", [(6, 10)], [(6, 10)], [(3, 7)]),
        ("AB", "TTTTTGGGG", [(1, 9)], [(1, 9)], []),
        ("AB", "GGGGCCCCC", [(7, 15)], [(7, 15)], [])]


def test_repetitions_et_ordre_different():
    # ACGT deux fois dans A ; TTGCA et ACGT dans l'ordre inverse en C
    r = resume(regions_communes("ACGTCACGT", "GGACGTGG", "CCACGTCC", 4))
    assert r[0] == ("ABC", "ACGT", [(1, 4), (6, 9)], [(3, 6)], [(3, 6)])
    r = resume(regions_communes("AATTGCACCACGT", "AATTGCACCACGT", "ACGTTTGCA", 5))
    assert ("ABC", "TTGCA", [(3, 7)], [(3, 7)], [(5, 9)]) in r


def test_une_difference_coupe_la_region():
    r = resume(regions_communes("ACGTACGGTT", "ACGTTCGGTT", "ACGTGCGGTT", 4))
    assert r == [("ABC", "CGGTT", [(6, 10)], [(6, 10)], [(6, 10)]), ("ABC", "ACGT", *[[(1, 4)]] * 3)]


def test_lettres_ambigues_et_casse():
    assert regions_communes("NNNNNN", "NNNNNN", "NNNNNN", 3) == []
    assert regions_communes("MXXXXL", "MXXXXL", "MXXXXL", 3) == []
    # dans une protéine, N est l'asparagine
    assert regions_communes("MKNNW", "mknnw", "MKNNW", 5)[0]["mot"] == "MKNNW"


def test_rien_en_commun_et_entrees_invalides():
    assert regions_communes("AAAAA", "CCCCC", "GGGGG", 3) == []
    for sequences, n in ((("", "A", "A"), 3), (("AC", "AC", "AC"), 1)):
        with pytest.raises(ValueError):
            regions_communes(*sequences, n)


# ------------------------------------------------ force brute
def force_brute(sequences, n):
    s = dict(zip(CLES, sequences))
    segments = {k: {x[i:j] for i in range(len(x)) for j in range(i + n, len(x) + 1)} for k, x in s.items()}
    attendu = set()
    for categorie in CATEGORIES:
        absentes = [k for k in CLES if k not in categorie]
        candidats = {m for m in set.intersection(*(segments[k] for k in categorie))
                     if not any(m[i:i + n] in s[k] for k in absentes for i in range(len(m) - n + 1))}
        for m in candidats:
            def couvert(x, debut):
                """L'occurrence est-elle contenue dans celle d'un candidat plus long ?"""
                return any(x[i:j] in candidats for i in range(debut + 1) for j in range(debut + len(m), len(x) + 1)
                           if j - i > len(m))
            if any(not couvert(s[k], d) for k in categorie for d in range(len(s[k])) if s[k].startswith(m, d)):
                attendu.add((categorie, m))
    return attendu


@pytest.mark.parametrize("graine", range(6))
def test_contre_la_force_brute(graine):
    h = random.Random(graine)
    for _ in range(40):
        alphabet = h.choice(["AC", "ACG", "ACGT"])
        base = "".join(h.choice(alphabet) for _ in range(12))
        sequences = []
        for _ in CLES:
            x = list(base)
            for _ in range(h.randint(0, 4)):
                x[h.randrange(len(x))] = h.choice(alphabet)
            sequences.append("".join(x[h.randint(0, 3):h.randint(8, 12)]))
        n = h.randint(2, 4)
        regions = regions_communes(*sequences, n)
        assert {(r["categorie"], r["mot"]) for r in regions} == force_brute(sequences, n), (sequences, n)
        assert len(regions) == len({(r["categorie"], r["mot"]) for r in regions})
        for r in regions:
            for k, x in zip(CLES, sequences):
                assert all(x[d - 1:f] == r["mot"] for d, f in r["positions"][k])
                assert bool(r["positions"][k]) == (k in r["categorie"])


def test_longues_sequences():
    """3 × 20 000 lettres apparentées : 13 s avec une recherche quadratique."""
    h = random.Random(5)
    base = "".join(h.choice("ACGT") for _ in range(20_000))
    # une substitution toutes les 100 lettres environ, à des endroits différents
    a, b, c = ("".join(h.choice("ACGT") if h.random() < 0.013 else x for x in base) for _ in CLES)
    debut = time.perf_counter()
    regions = regions_communes(a, b, c, 10)
    assert time.perf_counter() - debut < 4
    assert len(regions) > 300
    for r in regions[::25]:
        for k, x in zip(CLES, (a, b, c)):
            assert r["positions"][k] == (positions(r["mot"], x) if k in r["categorie"] else [])


def test_sequences_tres_repetees():
    # A^3000 est commun aux trois ; A^5000 commun à A et B contient des mots de C : pas une région à deux
    regions = regions_communes("A" * 8000, "A" * 5000, "A" * 3000, 10)
    assert [(r["categorie"], r["longueur"]) for r in regions] == [("ABC", 3000)]
    assert [len(regions[0]["positions"][k]) for k in CLES] == [5001, 2001, 1]


# ------------------------------------------------ présentation
def test_positions_couverture_export():
    assert positions("AA", "AAAA") == [(1, 2), (2, 3), (3, 4)]
    assert texte_positions([(1, 4), (6, 9)]) == "1–4, 6–9" and texte_positions([]) == "—"
    a = "TTTTTGGGGGCCCCC"
    regions = regions_communes(a, a, "AAGGGGGAA", 5)
    # en A : GGGGG (5) ; 1–9 et 7–15 couvrent les 15 positions
    assert couverture(regions, "A") == (5, 15) and couverture(regions, "C") == (5, 0)
    csv = vers_csv(*table_regions(regions, {"A": "x", "B": "y", "C": "z"})).splitlines()
    assert csv[1] == '"A, B et C",x + y + z,5,6-10,6-10,3-7,GGGGG,'
    assert csv[2] == ('"A et B, segment absent de C",x + y,9,1-9,1-9,,TTTTTGGGG,'
                      'Positions 6–9 en A et 6–9 en B : aussi '
                      'dans une région commune aux trois. Seul le segment entier est absent de C.')


def test_position_dans_les_deux_sortes_de_regions():
    a = "TTTTTGGGGGCCCCC"
    regions = regions_communes(a, a, "AAGGGGGAA", 5)
    trois = des_trois(regions)
    assert trois == {"A": [(6, 10)], "B": [(6, 10)], "C": [(3, 7)]}
    assert remarque(regions[0], trois) == ""
    assert "Positions 7–10 en A et 7–10 en B" in remarque(regions[2], trois)
    assert ": A 6–10, B 6–10." in chevauchement(regions)
    # mots de 5 de x aussi dans C : AAACC (1), AACCC (2), GGGTT (7), GGTTT (8) ; donc deux régions des trois,
    # 1–6 et 7–12. Les mots 3 à 6 n'y sont pas : région 3–10, dont toutes les positions sont dans l'une ou l'autre
    x = "AAACCCGGGTTT"
    regions = regions_communes(x, x, "GGGTTTAAACCC", 5)
    paire = [r for r in regions if r["categorie"] == "AB"]
    assert [r["mot"] for r in paire] == ["ACCCGGGT"] and "ACCCGGGT" not in "GGGTTTAAACCC"
    assert "3–10 en A et 3–10 en B" in remarque(paire[0], des_trois(regions))
    # aucune région des trois : rien à signaler
    assert chevauchement(regions_communes("ACGTT", "ACGTT", "CCCCC", 5)) == ""


def test_beaucoup_de_positions():
    assert fusionner([(5, 6), (1, 2), (3, 3), (9, 9)]) == [(1, 3), (5, 6), (9, 9)]
    # AAA dans A^10 : 8 positions qui se chevauchent, 10 lettres couvertes
    regions = regions_communes("A" * 10, "AAA", "AAA", 3)
    assert couverture(regions, "A") == (10, 0) and len(regions[0]["positions"]["A"]) == 8
    assert texte_positions(regions[0]["positions"]["A"], maximum=2) == "1–3, 2–4 et 6 autres"


def test_longueur_par_defaut():
    assert longueur_par_defaut(["ACGT"] * 3) == 10 and longueur_par_defaut(["ACGT", "MKV", "MKV"]) == 4
    # trop longues pour être alignées : log4(20 000²) = 14,3 et log20(20 000²) = 6,6, arrondis plus 2
    assert longueur_par_defaut(["ACGT" * 5000] * 3) == 17 and longueur_par_defaut(["MKVL" * 5000] * 3) == 9


def test_plafonds(monkeypatch):
    monkeypatch.setattr("core.regions.LETTRES_MAX", 30)
    with pytest.raises(ValueError, match="trop longues : 30 lettres"):
        regions_communes("A" * 11, "A" * 10, "A" * 10, 3)
    monkeypatch.setattr("core.regions.POSITIONS_MAX", 9)
    assert len(regions_communes("A" * 9, "A" * 3, "A" * 3, 3)) == 1       # 7 + 1 + 1 positions
    with pytest.raises(ValueError, match="augmente la longueur"):
        regions_communes("A" * 10, "A" * 3, "A" * 3, 3)
