import sys
import stat
import pytest
from core import msa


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
