import os
import sys
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest
from core import msa
from core.chemins import dossiers_outils
from core.fasta import lire_fasta


def _faux_programme(tmp_path, nom):
    """Script qui imite clustalo : recopie l'entrée en ajoutant un gap à la 1re séquence."""
    script = tmp_path / nom
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "a = sys.argv\n"
        "entree = a[a.index('-i') + 1]\n"
        "sortie = a[a.index('-o') + 1]\n"
        "lignes = open(entree).read().split('\\n')\n"
        "with open(sortie, 'w') as f:\n"
        "    for i, l in enumerate(lignes):\n"
        "        f.write((l + '-' if i == 1 else l) + '\\n')\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


@pytest.mark.skipif(sys.platform == "win32", reason="faux programme en script shell")
def test_aligner_multiple_avec_faux_programme(tmp_path):
    prog = _faux_programme(tmp_path, "clustalo")
    r = msa.aligner_multiple([("x y", "ACGT"), ("z", "ACGT")], programme=prog)
    assert r == [("x y", "ACGT-"), ("z", "ACGT")]


def test_programme_absent(monkeypatch):
    monkeypatch.setattr(msa, "trouver_programme", lambda dossiers=None: None)
    with pytest.raises(RuntimeError):
        msa.aligner_multiple([("a", "AC"), ("b", "AC")])


def test_moins_de_deux_sequences():
    with pytest.raises(ValueError):
        msa.aligner_multiple([("a", "AC")])


def test_programme_non_gere(tmp_path):
    with pytest.raises(ValueError):
        msa.aligner_multiple([("a", "AC"), ("b", "AC")], programme=str(tmp_path / "inconnu"))


def test_conservation():
    assert msa.conservation([("a", "AC-T"), ("b", "AGGT"), ("c", "ACGT")]) == "*  *"
    with pytest.raises(ValueError):
        msa.conservation([("a", "AC"), ("b", "A")])


def test_vers_fasta():
    assert msa.vers_fasta([("a", "AC-T"), ("b", "ACGT")], largeur=2) == ">a\nAC\n-T\n>b\nAC\nGT\n"


def _executable(chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("")
    chemin.chmod(0o755)
    return chemin


def test_trouver_programme_path_puis_tools(monkeypatch, tmp_path):
    chemins_path = {}
    monkeypatch.setattr(msa.shutil, "which", lambda nom: chemins_path.get(nom))
    assert msa.trouver_programme([tmp_path]) is None
    mafft = _executable(tmp_path / "mafft-win" / "mafft.bat")
    assert msa.trouver_programme([tmp_path, tmp_path / "mafft-win"]) == str(mafft)
    clustalo = _executable(tmp_path / "clustalo.exe")
    assert msa.trouver_programme([tmp_path]) == str(clustalo)        # Clustal Omega d'abord
    chemins_path["clustalo"] = "/usr/bin/clustalo"
    assert msa.trouver_programme([tmp_path]) == "/usr/bin/clustalo"  # le PATH d'abord


@pytest.mark.skipif(sys.platform == "win32", reason="pas de bit exécutable sous Windows")
def test_trouver_programme_ignore_non_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(msa.shutil, "which", lambda nom: None)
    (tmp_path / "clustalo").write_text("")                           # pas exécutable
    assert msa.trouver_programme([tmp_path]) is None


def test_conseil_installation():
    assert "tools" in msa.conseil_installation("win32")
    assert "apt" in msa.conseil_installation("linux")


# ---------------------------------------------------------------- outil utilisé, MUSCLE
def test_ordre_clustalo_mafft_muscle(monkeypatch, tmp_path):
    chemins_path = {"muscle": "/usr/bin/muscle"}        # MUSCLE du PATH : jamais utilisé
    monkeypatch.setattr(msa.shutil, "which", lambda nom: chemins_path.get(nom))
    assert msa.trouver_programme([tmp_path]) is None
    muscle = _executable(tmp_path / "muscle.exe")
    assert msa.trouver_programme([tmp_path]) == str(muscle)
    chemins_path["mafft"] = "/usr/bin/mafft"
    assert msa.trouver_programme([tmp_path]) == "/usr/bin/mafft"
    chemins_path["clustalo"] = "/usr/bin/clustalo"
    assert msa.trouver_programme([tmp_path]) == "/usr/bin/clustalo"


@pytest.mark.parametrize("fichier, stdout, stderr, attendu", [
    ("clustalo", "1.2.4\n", "", "Clustal Omega 1.2.4"),
    ("mafft.bat", "", "v7.526 (2024/Apr/26)\n", "MAFFT 7.526"),
    ("muscle.exe", "muscle 5.3.win64 [d9725ac]\nBuilt Nov 10 2024 22:59:05\n", "", "MUSCLE 5.3"),
    ("muscle", "", "", "MUSCLE"),
])
def test_decrire_programme(monkeypatch, fichier, stdout, stderr, attendu):
    monkeypatch.setattr(msa.subprocess, "run", lambda commande, **_: SimpleNamespace(
        stdout=stdout, stderr=stderr))
    assert msa.decrire_programme(os.path.join("tools", fichier)) == attendu


def test_decrire_programme_impossible(tmp_path):
    assert msa.decrire_programme(str(tmp_path / "muscle")) == "MUSCLE"      # n'existe pas


def test_outil_dans_le_texte_et_le_fasta(tmp_path):
    alignement = [("a", "AC-T"), ("b", "ACGT")]
    assert msa.texte_alignement(alignement, "MUSCLE 5.3").startswith("MUSCLE 5.3 : 2 séquences, 4 col")
    f = tmp_path / "x.fasta"
    f.write_text(msa.vers_fasta(alignement, outil="MUSCLE 5.3"))
    assert f.read_text().startswith(">a [outil=MUSCLE 5.3]\n")
    assert lire_fasta(f) == alignement                  # identifiants inchangés à la relecture


MUSCLE = next((str(d / f) for d in dossiers_outils() for f in msa.FICHIERS["muscle"]
               if (d / f).is_file() and os.access(d / f, os.X_OK)), None)
EXEMPLES = Path(__file__).parent.parent / "exemples"
muscle_present = pytest.mark.skipif(MUSCLE is None, reason="MUSCLE absent de tools/")


@muscle_present
@pytest.mark.parametrize("fichiers", [("trx2",), ("t1", "t2", "t3"), ("m1", "m2"), ("a2", "b2")])
def test_muscle_sur_les_exemples(fichiers):
    entrees = [e for nom in fichiers for e in lire_fasta(EXEMPLES / f"{nom}.fasta")]
    r = msa.aligner_multiple(entrees, programme=MUSCLE)
    assert [(i, s.replace("-", "")) for i, s in r] == entrees       # ordre et séquences intacts
    assert len({len(s) for _, s in r}) == 1


@muscle_present
def test_muscle_super5_et_version(monkeypatch):
    monkeypatch.setattr(msa, "SUPER5", 1)
    entrees = lire_fasta(EXEMPLES / "trx2.fasta")
    r = msa.aligner_multiple(entrees, programme=MUSCLE)
    assert [(i, s.replace("-", "")) for i, s in r] == entrees
    assert msa.decrire_programme(MUSCLE).startswith("MUSCLE 5.")
