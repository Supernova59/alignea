import subprocess
import sys
from pathlib import Path

import pytest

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
