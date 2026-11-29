import pytest
from core.fastq import (contenu_gc, couper_adaptateur, couper_qualite, lire_fastq,
                        nettoyer, qualite_par_position, statistiques_assemblage, vers_fastq)


def _read(ident, seq, qual_chars):
    return {"id": ident, "seq": seq, "qualites": [ord(c) - 33 for c in qual_chars]}


def test_aller_retour_fastq(tmp_path):
    reads = [_read("r1", "ACGT", "IIII"), _read("r2", "GGCC", "5#5#")]
    f = tmp_path / "x.fastq"
    f.write_text(vers_fastq(reads))
    assert lire_fastq(f) == reads
    assert reads[1]["qualites"] == [20, 2, 20, 2]      # '5' = Q20, '#' = Q2


def test_couper_qualite_fenetre_glissante():
    r = _read("r", "ACGTACGTAC", "IIIIII####")
    seq, qual = couper_qualite(r["seq"], r["qualites"], seuil=20, fenetre=4)
    assert seq == "ACGTA" and len(qual) == 5
    assert couper_qualite("ACGT", [40] * 4, 20, 4) == ("ACGT", [40] * 4)
    assert couper_qualite("AC", [2, 2], 20, 4) == ("", [])
    with pytest.raises(ValueError):
        couper_qualite("A", [40], fenetre=0)


def test_couper_adaptateur():
    ad = "AGATCGGAAGAGC"
    assert couper_adaptateur("ACGTACGT" + ad + "TTT", [40] * 24, ad)[:1] == ("ACGTACGT",)
    assert couper_adaptateur("ACGTACGTAGATCGG", [40] * 15, ad) == ("ACGTACGT", [40] * 8, True)
    assert couper_adaptateur("ACGTACGT", [40] * 8, ad)[2] is False       # rien à couper
    assert couper_adaptateur("ACGT", [40] * 4, "")[2] is False


def test_nettoyer_et_statistiques():
    reads = [_read("bon", "A" * 40, "I" * 40),
             _read("mauvais", "C" * 40, "I" * 10 + "#" * 30),
             _read("adaptateur", "ACGT" * 5 + "AGATCGGAAGAGC", "I" * 33)]
    gardes, st = nettoyer(reads, seuil=20, fenetre=4, longueur_min=15, adaptateur="AGATCGGAAGAGC")
    assert [r["id"] for r in gardes] == ["bon", "adaptateur"]
    assert (st["reads_avant"], st["reads_apres"], st["trop_courts"], st["adaptateurs"]) == (3, 2, 1, 1)
    assert st["bases_avant"] == 113 and st["bases_apres"] == 60


def test_gc_et_qualite_par_position():
    assert contenu_gc("GGCC") == 100.0 and contenu_gc("ATAT") == 0.0 and contenu_gc("NNNN") == 0.0
    assert contenu_gc("GCNN") == 100.0
    assert qualite_par_position([_read("a", "AC", "I5"), _read("b", "A", "5")]) == [30.0, 20.0]
    assert qualite_par_position([]) == []


def test_n50_l50():
    assert statistiques_assemblage([2, 2, 2, 3, 3, 4, 8, 8]) == {
        "contigs": 8, "total": 32, "plus_long": 8, "plus_court": 2, "N50": 8, "L50": 2}
    s = statistiques_assemblage([100, 80, 60, 40, 20])
    assert (s["N50"], s["L50"], s["total"]) == (80, 2, 300)
    with pytest.raises(ValueError):
        statistiques_assemblage([])
