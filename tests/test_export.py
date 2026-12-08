from core.export import fasta_aligne
from core.fasta import lire_fasta


def test_fasta_aligne_simple():
    assert fasta_aligne("a", "AC-T", "b", "ACGT") == ">a\nAC-T\n>b\nACGT\n"


def test_fasta_aligne_largeur():
    assert fasta_aligne("a", "ACGT", "b", "ACGT", largeur=2) == ">a\nAC\nGT\n>b\nAC\nGT\n"


def test_relecture_avec_gaps(tmp_path):
    f = tmp_path / "x.fasta"
    f.write_text(fasta_aligne("a", "AC-T", "b", "ACGT"))
    assert lire_fasta(f) == [("a", "AC-T"), ("b", "ACGT")]


from core.export import orfs_vers_gff3


def test_orfs_vers_gff3_vide():
    assert orfs_vers_gff3("chr1", []) == "##gff-version 3\n"


def test_orfs_vers_gff3_colonnes():
    orfs = [
        {"brin": "+", "cadre": 1, "debut": 10, "fin": 99, "longueur_aa": 29, "proteine": "M" * 29},
        {"brin": "-", "cadre": -2, "debut": 150, "fin": 300, "longueur_aa": 49, "proteine": "M" * 49},
    ]
    lignes = orfs_vers_gff3("seq test", orfs).strip().splitlines()
    assert lignes[0] == "##gff-version 3"
    assert len(lignes) == 3
    cols_1 = lignes[1].split("\t")
    assert len(cols_1) == 9
    assert cols_1 == ["seq_test", "Alignea", "ORF", "10", "99", ".", "+", "0", "ID=orf_1;frame=1;length_aa=29"]
    cols_2 = lignes[2].split("\t")
    assert cols_2[6] == "-"
    assert cols_2[8] == "ID=orf_2;frame=-2;length_aa=49"


from core.export import blocs_alignement, milieu_alignement


def test_milieu_alignement_core():
    assert milieu_alignement("AC-T", "AGGT") == "|  |"
    assert milieu_alignement("A-", "A-") == "| "


def test_blocs_alignement_core():
    assert blocs_alignement("ACG", "AGG", largeur=2) == ["AC", "| ", "AG", "", "G", "|", "G", ""]
