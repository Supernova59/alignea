"""Chemins qui dépendent du système : dossier de cache, dossier de l'application
(celui d'Alignea.exe une fois empaqueté) et dossiers d'outils externes (tools/).
Logique pure, sans Qt : le système, l'environnement et le dossier personnel sont des
paramètres, ce qui permet de tester Windows et macOS depuis Linux."""
import os
import shutil
import sys
from pathlib import Path

NOM = "Alignea"
ANCIEN_NOM = "Seqora"        # nom jusqu'à la v0.1.1


def dossier_cache(systeme=None, environ=None, maison=None, nom=NOM):
    """Dossier de cache (FASTA téléchargés, scénarios).
    Linux : ~/.cache/alignea ; Windows : %LOCALAPPDATA%\\Alignea\\cache ;
    macOS : ~/Library/Caches/Alignea."""
    systeme = systeme or sys.platform
    environ = os.environ if environ is None else environ
    maison = Path.home() if maison is None else Path(maison)
    if systeme == "win32":
        local = environ.get("LOCALAPPDATA")
        return (Path(local) if local else maison / "AppData" / "Local") / nom / "cache"
    if systeme == "darwin":
        return maison / "Library" / "Caches" / nom
    return maison / ".cache" / nom.lower()


def reprendre_ancien_cache(ancien=None, nouveau=None):
    """Au premier lancement sous le nouveau nom, copie le cache de Seqora (FASTA déjà
    téléchargés) ; l'ancien est laissé en place. Renvoie True si une copie a eu lieu.
    Sans gravité en cas d'échec : le cache se reconstitue."""
    ancien = Path(ancien or dossier_cache(nom=ANCIEN_NOM))
    nouveau = Path(nouveau or dossier_cache())
    if nouveau.exists() or not ancien.is_dir():
        return False
    try:
        shutil.copytree(ancien, nouveau, ignore=shutil.ignore_patterns("*.log"))
    except (OSError, shutil.Error):
        return False
    return True


def dossier_application(empaquete=None, executable=None, fichier=__file__):
    """Dossier d'Alignea.exe quand l'application est empaquetée (PyInstaller),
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
    """Chemin de l'icône PNG de l'application (assets/alignea.png)."""
    return (dossier_ressources() if base is None else Path(base)) / "assets" / "alignea.png"
