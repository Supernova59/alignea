import subprocess
import sys
from pathlib import Path

import pytest

from gui.verification import fichier_rapport


def test_module_sans_qt_a_l_import():
    code = ("import sys, gui.verification; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_fichier_rapport():
    assert fichier_rapport(["main.py"]) is None
    assert fichier_rapport(["Alignea.exe", "--auto-verification", "r.txt"]) == Path("r.txt")
    for argv in (["x", "--auto-verification"], ["x", "--auto-verification", "-v"]):
        with pytest.raises(SystemExit):
            fichier_rapport(argv)
