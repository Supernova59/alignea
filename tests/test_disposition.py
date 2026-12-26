import subprocess
import sys
from pathlib import Path

from gui.disposition import ecrire_tailles, lire_tailles, tailles_initiales


def test_module_sans_qt():
    code = ("import sys, gui.disposition; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_tailles_initiales():
    assert tailles_initiales(1000) == [750, 250]         # v0.4 : le dotplot passe de 60 à 75 %
    assert sum(tailles_initiales(777)) == 777
    assert tailles_initiales(0) == [0, 0]


def test_lire_et_ecrire_tailles():
    assert lire_tailles(ecrire_tailles([512, 300])) == [512, 300]
    assert lire_tailles(["512", "300"]) == [512, 300]     # liste renvoyée par QSettings
    assert lire_tailles((512, 300)) == [512, 300]


def test_tailles_incoherentes_ignorees():
    for valeur in (None, "", "abc", "600", "600,0", "600,-5", "1,2,3", 42, object()):
        assert lire_tailles(valeur) is None
