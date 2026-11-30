import subprocess
import sys
from pathlib import Path

import pytest

from gui.menus import DIALOGUES, GROUPES, ONGLETS, cible, entrees


def test_module_sans_qt():
    code = ("import sys, gui.menus; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def _sans_raccourci(libelle):
    return libelle.replace("&", "").rstrip("…")


def test_ordre_et_groupes_du_menu():
    assert [[_sans_raccourci(e[1]) for e in g] for g in GROUPES] == [
        ["Comparer A/B/C", "BLAST", "Recherche NCBI"],
        ["Motifs Prosite", "Traduction / ORF", "Hydropathie"],
        ["Significativité", "Alignement multiple", "Phylogénie"],
        ["Séquençage (FASTQ / N50)"],
        ["Programmation dynamique", "E-value", "Barème ADN", "Scénarios"],
    ]


def test_chaque_entree_vise_un_onglet_existant():
    for cle, _, dialogue, onglet in entrees():
        assert dialogue in DIALOGUES
        if dialogue in ONGLETS:
            assert onglet in ONGLETS[dialogue], cle
        else:
            assert onglet is None, cle


def test_tous_les_onglets_ont_une_entree():
    vises = {(d, o) for _, _, d, o in entrees()}
    for dialogue, onglets in ONGLETS.items():
        for onglet in onglets:
            assert (dialogue, onglet) in vises


def test_cles_et_raccourcis_uniques():
    cles = [e[0] for e in entrees()]
    assert len(cles) == len(set(cles))
    lettres = [e[1][e[1].index("&") + 1].lower() for e in entrees()]
    assert len(lettres) == len(set(lettres))


def test_cible():
    assert cible("phylogenie") == ("outils", "Phylogénie")
    assert cible("evalue") == ("cours", "E-value / bit-score")
    assert cible("blast") == ("blast", None)
    with pytest.raises(ValueError):
        cible("outils")
