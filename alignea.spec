# -*- mode: python ; coding: utf-8 -*-
"""Construction Windows d'Alignea avec PyInstaller (mode « onedir », sans console).

À lancer via build_windows.ps1 (ou : python -m PyInstaller --noconfirm --clean alignea.spec).
Résultat : dist/Alignea/Alignea.exe, avec à côté :
  _internal/   Python, Qt, numpy, matplotlib, Biopython…
  exemples/    FASTA de test (ouvrables depuis Fichier > Charger)
  LICENSE, THIRD_PARTY_LICENSES.md
  tools/       muscle/ (ajouté par build_windows.ps1) ; où déposer clustalo.exe ou MAFFT
Le bot Discord (bot/, discord.py) n'est pas inclus.
"""
import shutil
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

RACINE = Path(SPECPATH)
sys.path.insert(0, str(RACINE))
from core.version import LICENCE, NOM, VERSION, version_tuple  # noqa: E402

# propriétés d'Alignea.exe (clic droit > Propriétés > Détails), depuis core/version.py ;
# versioninfo dépend de pefile, installé avec PyInstaller sous Windows seulement
INFOS_VERSION = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo,
                                                     StringStruct, StringTable, VarFileInfo,
                                                     VarStruct, VSVersionInfo)
    INFOS_VERSION = VSVersionInfo(
        ffi=FixedFileInfo(filevers=version_tuple(), prodvers=version_tuple()),
        kids=[
            StringFileInfo([StringTable("040C04B0", [
                StringStruct("ProductName", NOM),
                StringStruct("FileDescription", f"{NOM} - bio-informatique"),
                StringStruct("FileVersion", VERSION),
                StringStruct("ProductVersion", VERSION),
                StringStruct("OriginalFilename", f"{NOM}.exe"),
                StringStruct("LegalCopyright", f"Copyright (C) 2026 Noé - {LICENCE}"),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x040C, 1200])]),
        ],
    )

ICONE = RACINE / "assets" / "alignea.ico"

# Biopython lit des fichiers de données à l'exécution : matrices BLOSUM/PAM
# (Bio/Align/substitution_matrices/data) et DTD/XSD pour Entrez.read (Bio/Entrez).
datas = collect_data_files("Bio")
# icône des fenêtres Qt (lue dans _internal/assets via core.chemins.icone_application)
datas += [(str(RACINE / "assets" / "alignea.png"), "assets")]
# licences aussi dans _internal/ (lisibles depuis l'application)
datas += [(str(RACINE / "LICENSE"), "."), (str(RACINE / "THIRD_PARTY_LICENSES.md"), ".")]

hiddenimports = (
    ["matplotlib.backends.backend_qtagg", "Bio.Entrez.Parser", "Bio.Blast.NCBIXML"]
    # importé dans un try/except par core/blast.py (repli silencieux s'il manque) : forcé ici
    + ["defusedxml", "defusedxml.ElementTree"]
    + collect_submodules("Bio.Align")
    # modules de l'application importés à l'intérieur de fonctions (chargement paresseux)
    + collect_submodules("core")
    + collect_submodules("gui")
)

excludes = [
    "bot", "discord", "aiohttp",                 # le bot reste hors de l'application
    "tkinter", "matplotlib.backends.backend_tkagg",
    "pytest", "_pytest", "IPython",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick",
    "PySide6.QtQml", "PySide6.QtMultimedia",
]

a = Analysis(
    ["main.py"],
    pathex=[str(RACINE)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,       # onedir : les DLL restent dans _internal/
    name="Alignea",
    console=False,               # application fenêtrée, sans console
    icon=str(ICONE) if ICONE.exists() else None,
    version=INFOS_VERSION,
    upx=False,                   # UPX augmente les faux positifs antivirus
    debug=False,
    strip=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Alignea",
)

# À côté d'Alignea.exe : exemples/ (accessibles à l'utilisateur) et tools/ (outils externes).
DOSSIER = Path(DISTPATH) / "Alignea"
shutil.copytree(RACINE / "exemples", DOSSIER / "exemples", dirs_exist_ok=True)
# licences à côté de l'exe (donc dans le zip distribué)
for licence in ("LICENSE", "THIRD_PARTY_LICENSES.md"):
    shutil.copy2(RACINE / licence, DOSSIER / licence)
(DOSSIER / "tools").mkdir(exist_ok=True)
(DOSSIER / "tools" / "LISEZ-MOI.txt").write_text(
    "Alignement multiple : MUSCLE est inclus (dossier muscle). Pour utiliser un autre\n"
    "programme à sa place, déposez ici clustalo.exe (Clustal Omega) ou le dossier\n"
    "de MAFFT pour Windows (contenant mafft.bat). Un sous-dossier issu\n"
    "d'une archive décompressée convient aussi. Voir docs/windows.md.\n",
    encoding="utf-8")
