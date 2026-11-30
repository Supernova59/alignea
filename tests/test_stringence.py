import subprocess
import sys
from pathlib import Path

from gui.stringence import ajuster_seuil, nature, stringence_par_defaut


def test_module_sans_qt():
    code = ("import sys, gui.stringence; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_defauts_selon_le_type():
    assert stringence_par_defaut(["nucleotide", "nucleotide"]) == (8, 8)
    assert stringence_par_defaut(["proteine", "proteine"]) == (11, 6)
    assert stringence_par_defaut(["nucleotide", "proteine"]) == (11, 6)
    assert stringence_par_defaut([None, None]) == (8, 8)          # rien de chargé
    assert nature(["proteine", None]) == "proteine"


def test_ajuster_seuil():
    assert ajuster_seuil(8, 8, 3) == 3        # exact reste exact (scénarios fenêtre 3)
    assert ajuster_seuil(8, 8, 15) == 15
    assert ajuster_seuil(6, 11, 15) == 6      # seuil réglé conservé
    assert ajuster_seuil(6, 11, 4) == 4       # borné par la fenêtre
    assert ajuster_seuil(1, 5, 1) == 1
