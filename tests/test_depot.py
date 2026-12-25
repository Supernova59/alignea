import subprocess
import sys
from pathlib import Path

import pytest

from gui.depot import repartir


def test_module_sans_qt():
    code = ("import sys, gui.depot; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


@pytest.mark.parametrize("a, b, attendu", [
    (False, False, ("charger", {"A": "x.fa"})),
    (True, False, ("charger", {"B": "x.fa"})),
    (False, True, ("charger", {"A": "x.fa"})),
    # v0.3 : plus de question, la séquence va dans la liste et l'utilisateur choisit
    (True, True, ("liste", ["x.fa"])),
])
def test_un_fichier(a, b, attendu):
    assert repartir(["x.fa"], a, b) == attendu


@pytest.mark.parametrize("a, b", [(False, False), (True, True)])
def test_deux_fichiers(a, b):
    assert repartir(["x.fa", "y.fa"], a, b) == ("charger", {"A": "x.fa", "B": "y.fa"})


def test_session():
    assert repartir(["S.JSON"], True, True) == ("session", "S.JSON")
    assert repartir(["s.json", "x.fa"], False, False)[0] == "refuser"


def test_refus():
    assert repartir([], False, False)[0] == "refuser"


@pytest.mark.parametrize("a, b", [(False, False), (True, False), (True, True)])
def test_autant_de_fichiers_qu_on_veut(a, b):
    # refusé avant la v0.3 ; aucun ne va dans A ou B d'office
    assert repartir(["1", "2", "3"], a, b) == ("liste", ["1", "2", "3"])
