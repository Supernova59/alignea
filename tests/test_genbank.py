import pytest

from core.genbank import detecter_format, lire_enregistrements, lire_sequences

GENBANK_EXEMPLE = """LOCUS       TEST_SEQ                  24 bp    DNA     linear   UNK 01-JAN-2026
DEFINITION  Sequence de test avec CDS simple, join et complement.
ACCESSION   TEST_SEQ
FEATURES             Location/Qualifiers
     source          1..24
     CDS             1..9
                     /gene="geneA"
                     /product="proteine A"
     CDS             join(13..18,19..24)
                     /gene="geneB"
                     /product="proteine B epissée"
     CDS             complement(join(1..3,10..12))
                     /gene="geneC"
                     /product="proteine C brin moins"
ORIGIN
        1 atggcttaac ccatggggtt ttga
//
"""

EMBL_EXEMPLE = """ID   EMBL_TEST; SV 1; linear; genomic DNA; STD; PRO; 9 BP.
XX
DE   Test EMBL minimal.
XX
FH   Key             Location/Qualifiers
FH
FT   CDS             1..9
FT                   /gene="emA"
FT                   /product="produit EMBL"
XX
SQ   Sequence 9 BP;
     atggcttaa                                                         9
//
"""


def test_lecture_genbank_cds_join_complement(tmp_path):
    gb = tmp_path / "test.gb"
    gb.write_text(GENBANK_EXEMPLE)
    assert detecter_format(gb) == "genbank"

    recs = lire_enregistrements(gb)
    assert len(recs) == 1
    rec = recs[0]
    assert rec["id"] == "TEST_SEQ"
    assert len(rec["sequence"]) == 24
    assert len(rec["cds"]) == 3

    c1 = rec["cds"][0]
    assert c1["gene"] == "geneA"
    assert c1["brin"] == "+"
    assert c1["sequence_adn"] == "ATGGCTTAA"
    assert c1["proteine"] == "MA"

    c2 = rec["cds"][1]
    assert c2["exons"] == [(13, 18), (19, 24)]
    assert c2["sequence_adn"] == "ATGGGGTTTTGA"
    assert c2["proteine"] == "MGF"

    c3 = rec["cds"][2]
    assert c3["brin"] == "-"
    assert c3["sequence_adn"] == "GGGCAT"


def test_lecture_embl_et_lire_sequences(tmp_path):
    em = tmp_path / "test.embl"
    em.write_text(EMBL_EXEMPLE)
    assert detecter_format(em) == "embl"

    recs = lire_enregistrements(em)
    assert recs[0]["cds"][0]["proteine"] == "MA"

    seqs = lire_sequences(em)
    assert seqs == [("EMBL_TEST.1", "ATGGCTTAA")]


def test_format_non_genbank_leve_erreur(tmp_path):
    fa = tmp_path / "a.fasta"
    fa.write_text(">a\nACGT\n")
    with pytest.raises(ValueError):
        lire_enregistrements(fa)
