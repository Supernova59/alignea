import subprocess
import sys
from pathlib import Path
import io

import pytest

from core.blast import analyser_xml
from bot import format as fmt


def test_format_sans_discord():
    code = ("import sys, bot.format; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('discord', 'gui', 'PySide6')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


# ---------------------------------------------------------------- bloc_code
def test_bloc_code_court():
    assert fmt.bloc_code("abc") == ("```\nabc\n```", False)


def test_bloc_code_limite():
    texte = "\n".join("ligne %04d" % i for i in range(500))
    message, tronque = fmt.bloc_code(texte)
    assert tronque and len(message) <= 2000
    assert message.startswith("```\nligne 0000") and message.endswith("pièce jointe)\n```")
    assert "\nligne" in message and message.count("```") == 2
    exact = "x" * (2000 - 8)
    assert fmt.bloc_code(exact) == ("```\n" + exact + "\n```", False)


# ---------------------------------------------------------------- entrées
def test_lire_entree():
    assert fmt.lire_entree("acgt\nac", 10) == [("sequence", "ACGTAC")]
    with pytest.raises(ValueError, match="aucune"):
        fmt.lire_entree("   ", 10)
    with pytest.raises(ValueError, match="maximum 3"):
        fmt.lire_entree(">x\nACGT", 3)


def test_decoder_fichier():
    assert fmt.decoder_fichier(b">a\nAC\n") == ">a\nAC\n"
    with pytest.raises(ValueError, match="texte"):
        fmt.decoder_fichier(b"\xff\xfe\x00")
    with pytest.raises(ValueError, match="trop gros"):
        fmt.decoder_fichier(b"A" * (fmt.MAX_FICHIER + 1))


# ---------------------------------------------------------------- commandes
def test_texte_evalue():
    t = fmt.texte_evalue(40, 2 ** 20, 2 ** 20, bits=True)
    assert "bit-score : 40.00" in t and "E-value : 1 " in t
    assert "bit-score : 43.13" in fmt.texte_evalue(100, 250, 10 ** 6)
    with pytest.raises(ValueError):
        fmt.texte_evalue(10, 0, 5)


def test_texte_orfs_proteine_complete():
    t = fmt.texte_orfs(">s1\nCCATGGCTGCTGCTGCTGCTTAAGG", minimum=5)
    assert "s1 : 1 ORF" in t and "+ cadre  3  3-23  6 aa  MAAAAA" in t
    with pytest.raises(ValueError, match="ADN"):
        fmt.texte_orfs("MKVLWQE")
    with pytest.raises(ValueError, match="maximum"):
        fmt.texte_orfs("A" * (fmt.MAX_ORF + 1))


def test_texte_align():
    t = fmt.texte_align("ACGTACGT", ">b\nACGTACGT")
    assert "score : 8" in t and "identité : 100.0 %" in t and "ACGTACGT\n||||||||\nACGTACGT" in t
    assert "mode semi-global" in fmt.texte_align("ACGTAC", "GTA", "semi")
    assert "BLOSUM62" in fmt.texte_align("MKVLAA", "MKVLAA", "local")
    with pytest.raises(ValueError, match="mode"):
        fmt.texte_align("AC", "AC", "autre")
    with pytest.raises(ValueError, match="maximum"):
        fmt.texte_align("A" * (fmt.MAX_ALIGN + 1), "AC")


def test_texte_n50():
    fasta = "".join(f">c{i}\n{'A' * n}\n" for i, n in enumerate((50, 80, 30, 70, 40, 30)))
    assert "N50 : 70 | L50 : 2" in fmt.texte_n50(fasta)
    with pytest.raises(ValueError):
        fmt.texte_n50("")


# ---------------------------------------------------------------- blast
# résultat BLAST XML d'exemple (format NCBI, deux hits, requête de 100 résidus)
XML_BLAST = """<?xml version="1.0"?>
<BlastOutput>
  <BlastOutput_program>blastp</BlastOutput_program>
  <BlastOutput_query-ID>Query_1</BlastOutput_query-ID>
  <BlastOutput_query-def>requete</BlastOutput_query-def>
  <BlastOutput_query-len>100</BlastOutput_query-len>
  <BlastOutput_param><Parameters><Parameters_expect>0.01</Parameters_expect></Parameters></BlastOutput_param>
  <BlastOutput_iterations><Iteration><Iteration_iter-num>1</Iteration_iter-num><Iteration_hits>
    <Hit><Hit_num>1</Hit_num><Hit_id>sp|P10599|THIO_HUMAN</Hit_id>
      <Hit_def>RecName: Full=Thioredoxin; Short=Trx; AltName: Full=ATL-derived factor</Hit_def>
      <Hit_accession>P10599</Hit_accession><Hit_len>105</Hit_len><Hit_hsps><Hsp>
        <Hsp_num>1</Hsp_num><Hsp_bit-score>200.3</Hsp_bit-score><Hsp_score>508</Hsp_score>
        <Hsp_evalue>2.5e-60</Hsp_evalue><Hsp_query-from>1</Hsp_query-from><Hsp_query-to>100</Hsp_query-to>
        <Hsp_hit-from>5</Hsp_hit-from><Hsp_hit-to>104</Hsp_hit-to>
        <Hsp_identity>80</Hsp_identity><Hsp_positive>90</Hsp_positive><Hsp_gaps>0</Hsp_gaps>
        <Hsp_align-len>100</Hsp_align-len><Hsp_qseq>MVK</Hsp_qseq><Hsp_hseq>MVK</Hsp_hseq>
        <Hsp_midline>MVK</Hsp_midline></Hsp></Hit_hsps></Hit>
    <Hit><Hit_num>2</Hit_num><Hit_id>sp|P0AA25|THIO_ECOLI</Hit_id>
      <Hit_def>RecName: Full=Thioredoxin 1</Hit_def>
      <Hit_accession>P0AA25</Hit_accession><Hit_len>109</Hit_len><Hit_hsps><Hsp>
        <Hsp_num>1</Hsp_num><Hsp_bit-score>40.0</Hsp_bit-score><Hsp_score>92</Hsp_score>
        <Hsp_evalue>1e-10</Hsp_evalue><Hsp_query-from>20</Hsp_query-from><Hsp_query-to>69</Hsp_query-to>
        <Hsp_hit-from>10</Hsp_hit-from><Hsp_hit-to>59</Hsp_hit-to>
        <Hsp_identity>25</Hsp_identity><Hsp_positive>35</Hsp_positive><Hsp_gaps>0</Hsp_gaps>
        <Hsp_align-len>50</Hsp_align-len><Hsp_qseq>MSY</Hsp_qseq><Hsp_hseq>MSY</Hsp_hseq>
        <Hsp_midline>MSY</Hsp_midline></Hsp></Hit_hsps></Hit>
  </Iteration_hits></Iteration></BlastOutput_iterations>
</BlastOutput>"""


def test_texte_blast_sur_xml_exemple():
    texte = fmt.texte_blast(analyser_xml(io.StringIO(XML_BLAST)), "blastp", "swissprot")
    lignes = texte.splitlines()
    assert lignes[0] == "blastp contre swissprot : 2 hit(s)"
    assert lignes[2].split() == ["accession", "description", "E-value", "ident", "couv"]
    assert lignes[3].split()[0] == "P10599" and lignes[3].split()[1] == "Thioredoxin"
    assert lignes[3].split()[-3:] == ["2.5e-60", "80.0%", "100%"]
    assert lignes[4].split()[-3:] == ["1e-10", "50.0%", "50%"]
    assert len({len(l) for l in lignes[2:]}) == 1          # colonnes alignées
    assert not fmt.bloc_code(texte)[1]                     # tient dans un message


def test_description_courte():
    assert fmt.description_courte("RecName: Full=Thioredoxin 1; Short=Trx-1") == "Thioredoxin 1"
    assert fmt.description_courte("Homo sapiens TXN mRNA") == "Homo sapiens TXN mRNA"
    long = fmt.texte_blast([{"accession": "X", "titre": "a" * 50, "evalue": 0.0,
                             "identite": 100.0, "couverture": 100.0}], "blastn", "nt")
    assert "a" * 29 + "…" in long and "a" * 31 not in long


def test_texte_blast_vide():
    assert fmt.texte_blast([], "blastn", "nt") == "blastn contre nt : 0 hit(s)\naucun hit significatif"


def test_sequence_blast():
    assert fmt.sequence_blast(">q\nmshy ielt\neenfes\n") == "MSHYIELTEENFES"
    with pytest.raises(ValueError, match="une seule"):
        fmt.sequence_blast(">a\nACGT\n>b\nACGT\n")
    with pytest.raises(ValueError, match="maximum"):
        fmt.sequence_blast("A" * (fmt.MAX_BLAST + 1))
    assert "tblastx" in fmt.PROGRAMMES_BLAST and fmt.BASES_BLAST[:3] == ("refseq_rna", "refseq_genomic", "nt")
