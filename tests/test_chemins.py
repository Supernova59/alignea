import subprocess
import sys
from pathlib import Path, PureWindowsPath

from core import chemins


def test_module_sans_qt():
    code = ("import sys, core.chemins; "
            "assert not [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'matplotlib')]")
    subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent.parent)


def test_cache_linux_inchange():
    assert chemins.dossier_cache("linux", {}, "/home/a") == Path("/home/a/.cache/seqora")
    # XDG_CACHE_HOME est ignoré, comme avant (aucun changement sous Linux)
    assert chemins.dossier_cache("linux", {"XDG_CACHE_HOME": "/x"}, "/home/a") == \
        Path("/home/a/.cache/seqora")


def test_cache_windows_et_macos():
    win = chemins.dossier_cache("win32", {"LOCALAPPDATA": r"C:\Users\a\AppData\Local"}, "/m")
    assert PureWindowsPath(str(win)) == PureWindowsPath(r"C:\Users\a\AppData\Local\Seqora\cache")
    sans_variable = chemins.dossier_cache("win32", {}, "/m")
    assert sans_variable.parts[-4:] == ("AppData", "Local", "Seqora", "cache")
    assert chemins.dossier_cache("darwin", {}, "/Users/a") == Path("/Users/a/Library/Caches/Seqora")


def test_dossier_application():
    racine = Path(__file__).resolve().parent.parent
    assert chemins.dossier_application(empaquete=False) == racine
    exe = Path("/opt/Seqora/Seqora.exe")
    assert chemins.dossier_application(empaquete=True, executable=str(exe)) == exe.parent


def test_dossiers_outils(tmp_path):
    assert chemins.dossiers_outils(tmp_path) == [tmp_path / "tools"]     # absent : rien d'autre
    (tmp_path / "tools" / "clustal-omega-1.2.2-win64").mkdir(parents=True)
    (tmp_path / "tools" / "lisez-moi.txt").write_text("x")
    assert chemins.dossiers_outils(tmp_path) == [tmp_path / "tools",
                                                 tmp_path / "tools" / "clustal-omega-1.2.2-win64"]


def test_dossier_ressources():
    racine = Path(__file__).resolve().parent.parent
    assert chemins.dossier_ressources(empaquete=False) == racine
    interne = Path("/opt/Seqora/_internal")
    assert chemins.dossier_ressources(empaquete=True, interne=str(interne)) == interne


def test_icone_application_presente():
    icone = chemins.icone_application()
    assert icone == Path(__file__).resolve().parent.parent / "assets" / "seqora.png"
    assert icone.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
