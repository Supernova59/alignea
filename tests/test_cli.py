import subprocess
import sys
from pathlib import Path

import pytest

from bioapp_cli import main


def _fasta(tmp_path, nom, *entrees):
    f = tmp_path / nom
    f.write_text("".join(f">{i}\n{s}\n" for i, s in entrees))
    return str(f)


def test_cli_sans_gui():
    # sous-processus : les autres tests ont pu importer gui/ dans ce même interpréteur
    code = ("import sys, bioapp_cli; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('gui', 'PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_sous_commande_obligatoire(capsys):
    with pytest.raises(SystemExit):
        main([])


# ---------------------------------------------------------------- align
def test_align_global_adn(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("a", "ACGTACGT"))
    b = _fasta(tmp_path, "b.fa", ("b", "ACGTACGT"))
    assert main(["align", a, b]) == 0
    sortie = capsys.readouterr().out
    assert "score : 8" in sortie and "identité : 100.0 %" in sortie
    assert "ACGTACGT\n||||||||\nACGTACGT" in sortie


def test_align_local_matrice(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("p1", "GGGGMKVLAAGGGG"))
    b = _fasta(tmp_path, "b.fa", ("p2", "MKVLAA"))
    assert main(["align", a, b, "--mode", "local", "--matrice", "BLOSUM62"]) == 0
    sortie = capsys.readouterr().out
    assert "mode local" in sortie and "BLOSUM62" in sortie
    assert "MKVLAA\n||||||\nMKVLAA" in sortie


def test_align_semi_alias(tmp_path, capsys):
    a = _fasta(tmp_path, "a.fa", ("a", "ACGTAC"))
    b = _fasta(tmp_path, "b.fa", ("b", "GTA"))
    assert main(["align", a, b, "--mode", "semi"]) == 0
    assert "mode semi-global" in capsys.readouterr().out


def test_align_fichier_absent(tmp_path, capsys):
    assert main(["align", str(tmp_path / "x.fa"), str(tmp_path / "y.fa")]) == 1
    assert "erreur" in capsys.readouterr().err
