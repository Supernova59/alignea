import os

import pytest

from core.alignement import aligner_complet
from core.processus import CELLULES_PROCESSUS, executer, executer_isole


def test_meme_resultat_dans_un_autre_processus():
    assert executer_isole(aligner_complet, "ACGT", "AGT", mode="local") == \
        aligner_complet("ACGT", "AGT", mode="local")
    assert executer_isole(os.getpid) != os.getpid()


def test_petit_calcul_sur_place():
    assert executer(CELLULES_PROCESSUS, os.getpid) == os.getpid()
    assert executer(CELLULES_PROCESSUS + 1, os.getpid) != os.getpid()


def test_erreur_transmise():
    with pytest.raises(ValueError, match="mode doit être"):
        executer_isole(aligner_complet, "A", "A", mode="xyz")


def test_processus_mort():
    with pytest.raises(RuntimeError, match="interrompu"):
        executer_isole(os._exit, 1)
