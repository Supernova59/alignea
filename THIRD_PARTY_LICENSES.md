# Licences des composants tiers

Alignea est distribué sous GPL-3.0-or-later (voir `LICENSE`). Il s'appuie sur les
bibliothèques suivantes, chacune sous sa propre licence. Les licences ci-dessous ont été
relevées dans les métadonnées des paquets installés (`requirements.txt`), pas devinées.

| Composant | Version | Licence | Lien |
|---|---|---|---|
| PySide6 / Qt for Python (et shiboken6) | 6.12.0 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only (utilisé ici sous LGPL-3.0) | https://pyside.org — https://doc.qt.io/qtforpython |
| Qt (bibliothèques embarquées par PySide6) | 6.12 | LGPL-3.0 | https://www.qt.io/licensing/open-source-lgpl-obligations |
| Biopython | 1.88 | Biopython License Agreement (certains fichiers : au choix, Biopython License Agreement ou BSD 3-Clause) | https://biopython.org — https://github.com/biopython/biopython/blob/master/LICENSE.rst |
| NumPy | 2.2.6 | BSD 3-Clause (« NumPy license ») ; les roues incluent aussi OpenBLAS et d'autres composants listés dans leur `LICENSE.txt` | https://numpy.org — https://github.com/numpy/numpy/blob/main/LICENSE.txt |
| matplotlib | 3.10.9 | Matplotlib License (fondée sur la PSF License) ; polices DejaVu et STIX sous leurs licences | https://matplotlib.org — https://matplotlib.org/stable/project/license.html |
| pypresence | 4.6.2 | MIT | https://github.com/qwertyquerty/pypresence |
| defusedxml | 0.7.1 | Python Software Foundation License | https://github.com/tiran/defusedxml |
| MUSCLE (programme séparé, `tools\muscle` de l'application Windows) | 5.3 | GPL-3.0 | https://github.com/rcedgar/muscle |
| discord.py (bot uniquement, non inclus dans Alignea.exe) | 2.6.4 | MIT | https://github.com/Rapptz/discord.py |

Autres dépendances embarquées par matplotlib : Pillow (MIT-CMU), contourpy (BSD 3-Clause),
cycler (BSD), fonttools (MIT), kiwisolver (BSD), packaging (Apache-2.0 OR BSD-2-Clause),
pyparsing (MIT), python-dateutil (Apache-2.0 / BSD), six (MIT). L'application Windows
embarque aussi l'interpréteur Python (Python Software Foundation License).

## MUSCLE et la GPL-3.0

L'application Windows livre `tools\muscle\muscle.exe`, le binaire officiel non modifié de
MUSCLE 5.3 (Robert C. Edgar), lancé comme programme séparé. Le texte de sa licence est à côté
(`tools\muscle\LICENSE`) et ses sources sont jointes à chaque release d'Alignea qui l'inclut
(`muscle-5.3-sources.zip`). `vcomp140.dll`, dans le même dossier, est le moteur OpenMP de
Microsoft Visual C++ (composant redistribuable, licence Microsoft).

## Qt et la LGPL-3.0

L'application Windows (mode *onedir* de PyInstaller) livre les bibliothèques Qt sous forme de
DLL séparées dans `_internal\` : elles peuvent être remplacées par une autre version
compatible, comme le demande la LGPL-3.0. Le code source de Qt et de PySide6 est disponible
sur https://code.qt.io.

Les textes complets des licences sont fournis avec chaque paquet (dossiers `*.dist-info`).
