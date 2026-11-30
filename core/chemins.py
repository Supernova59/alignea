"""Chemins qui dépendent du système : dossier de cache, dossier de l'application
(celui de Seqora.exe une fois empaqueté) et dossiers d'outils externes (tools/).
Logique pure, sans Qt : le système, l'environnement et le dossier personnel sont des
paramètres, ce qui permet de tester Windows et macOS depuis Linux."""
import os
import sys
from pathlib import Path

NOM = "Seqora"


def dossier_cache(systeme=None, environ=None, maison=None):
    """Dossier de cache (FASTA téléchargés, scénarios).
    Linux : ~/.cache/seqora (inchangé) ; Windows : %LOCALAPPDATA%\\Seqora\\cache ;
    macOS : ~/Library/Caches/Seqora."""
    systeme = systeme or sys.platform
    environ = os.environ if environ is None else environ
    maison = Path.home() if maison is None else Path(maison)
    if systeme == "win32":
        local = environ.get("LOCALAPPDATA")
        return (Path(local) if local else maison / "AppData" / "Local") / NOM / "cache"
    if systeme == "darwin":
        return maison / "Library" / "Caches" / NOM
    return maison / ".cache" / "seqora"


def dossier_application(empaquete=None, executable=None, fichier=__file__):
    """Dossier de Seqora.exe quand l'application est empaquetée (PyInstaller),
    sinon la racine du projet."""
    if empaquete is None:
        empaquete = getattr(sys, "frozen", False)
    if empaquete:
        return Path(executable or sys.executable).resolve().parent
    return Path(fichier).resolve().parent.parent


def dossiers_outils(base=None):
    """tools/ à côté de l'application, puis ses sous-dossiers directs (une archive
    Clustal Omega ou MAFFT décompressée telle quelle y crée un sous-dossier)."""
    tools = (dossier_application() if base is None else Path(base)) / "tools"
    if not tools.is_dir():
        return [tools]
    return [tools] + sorted(p for p in tools.iterdir() if p.is_dir())


def dossier_ressources(empaquete=None, interne=None, fichier=__file__):
    """Dossier des ressources embarquées (assets/) : _internal/ de PyInstaller
    (sys._MEIPASS) une fois empaquetée, sinon la racine du projet."""
    if empaquete is None:
        empaquete = getattr(sys, "frozen", False)
    if empaquete:
        return Path(interne or getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(fichier).resolve().parent.parent


def icone_application(base=None):
    """Chemin de l'icône PNG de l'application (assets/seqora.png)."""
    return (dossier_ressources() if base is None else Path(base)) / "assets" / "seqora.png"
