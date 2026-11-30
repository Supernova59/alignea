from core.fasta import lire_fasta

def test_lire_fasta(tmp_path):
    f = tmp_path / "x.fasta"
    f.write_text(">seq1\nACGT\nACGT\n>seq2\nTTTT\n")
    assert lire_fasta(f) == [("seq1", "ACGTACGT"), ("seq2", "TTTT")]


def test_lire_fasta_texte():
    from core.fasta import lire_fasta_texte
    assert lire_fasta_texte("") == []
    assert lire_fasta_texte(" acg t\nAA ") == [("sequence", "acgtAA")]
    assert lire_fasta_texte(">a desc\nAC\nGT\n>b\nTT\n") == [("a", "ACGT"), ("b", "TT")]
