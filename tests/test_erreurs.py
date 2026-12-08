import subprocess
import sys
from pathlib import Path

from gui import erreurs


def test_module_sans_qt_a_l_import():
    code = ("import sys, gui.erreurs; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def _exception():
    try:
        raise ValueError("test de diagnostic")
    except ValueError:
        return sys.exc_info()


def test_rapport_diagnostic():
    rapport = erreurs.rapport_diagnostic(*_exception())
    assert rapport.startswith("Alignea ")
    assert "Système :" in rapport and "Python :" in rapport
    assert "ValueError: test de diagnostic" in rapport


def test_journal(tmp_path):
    chemin = erreurs.ecrire_journal("première", tmp_path)
    erreurs.ecrire_journal("seconde", tmp_path)
    texte = chemin.read_text(encoding="utf-8")
    assert chemin.name == "alignea.log" and "première" in texte and "seconde" in texte


def test_journal_impossible_ne_plante_pas(tmp_path):
    fichier = tmp_path / "pas-un-dossier"
    fichier.write_text("x")
    assert erreurs.ecrire_journal("x", fichier) is None
