# Alignea sous Windows

Alignea peut être construit en application Windows autonome (`Alignea.exe`) avec PyInstaller,
en mode *onedir* : un dossier `dist\Alignea\` qui contient l'exécutable et ses bibliothèques.
Ce mode démarre plus vite que le mode *onefile* et déclenche moins de faux positifs antivirus.

La construction se fait **sous Windows** (PowerShell) : PyInstaller ne fait pas de
compilation croisée depuis Linux ou WSL.

## Vérifier le téléchargement

Si tu télécharges l'application déjà construite (page Releases du dépôt), vérifie que le zip
n'a pas été altéré en comparant son empreinte SHA-256 à celle publiée ici :

```powershell
Get-FileHash .\Seqora-windows-v0.1.1.zip -Algorithm SHA256
```

| Fichier | SHA-256 |
|---|---|
| `Seqora-windows-v0.1.1.zip` | `83F1BB06E62444FEFDDAE12AFBC28E26AF894B6C6E8B06808A2DE2B516138FAA` |

À partir de la v0.1.2, l'empreinte est publiée avec la release, dans le fichier `.sha256` joint
au zip.

Les deux valeurs doivent être identiques (la casse ne compte pas). Sinon, ne lance pas
l'application et télécharge-la de nouveau depuis la page Releases.

## 1. Installer Python pour Windows

Python 3.10 à 3.13, version 64 bits. Le plus simple, avec winget :

```powershell
winget install Python.Python.3.12
```

Sinon, l'installeur de <https://www.python.org/downloads/windows/> : cocher
« Add python.exe to PATH » (le lanceur `py` est installé par défaut). Vérifier :

```powershell
py -3 --version
```

## 2. Construire

Depuis une copie du projet **sur un disque Windows** (construire dans `\\wsl$\…` fonctionne
mais est très lent) :

```powershell
cd C:\Users\<toi>\alignea-build
powershell -ExecutionPolicy Bypass -File .\build_windows.ps1
```

Le script crée `.venv-win\`, installe `requirements.txt` et PyInstaller (environ 500 Mo à
télécharger la première fois, à cause de PySide6), construit, télécharge MUSCLE (SHA-256
vérifié), puis lance
`Alignea.exe --auto-verification` et affiche le rapport, qui doit se terminer par
`RESULTAT OK`. Options :

- `-Propre` : repart de zéro (supprime `build\`, `dist\`, `.venv-win\`) ;
- `-Python "C:\chemin\python.exe"` : choisir l'interpréteur ;
- `-SansVerification` : ne pas lancer l'auto-vérification.

Résultat :

```
dist\Alignea\
├── Alignea.exe
├── _internal\     (Python, Qt, numpy, matplotlib, Biopython…)
├── exemples\      (FASTA de test)
└── tools\         (MUSCLE inclus, autres outils facultatifs : voir ci-dessous)
```

Pour distribuer l'application, zipper **tout** le dossier `dist\Alignea` : l'exe seul ne
fonctionne pas.

## 3. Alignement multiple

**MUSCLE 5.3 est inclus par défaut** (`tools\muscle\`) : il n'y a rien à installer. Si Clustal
Omega ou MAFFT est installé, Alignea l'utilise à sa place, dans cet ordre : Clustal Omega, MAFFT,
MUSCLE. L'outil et sa version figurent dans le résultat, le FASTA exporté et le rapport HTML.

Clustal Omega et MAFFT sont cherchés dans le `PATH`, puis dans `tools\` à côté de `Alignea.exe`,
y compris dans un sous-dossier direct :

- **Clustal Omega** (facultatif) : `clustal.org` **n'est plus le site officiel** (domaine transféré
  en janvier 2026, redirigé vers un site sans rapport) : n'y télécharge rien. À la place :
  - Alignea lancé sous Linux ou WSL : `sudo apt install clustalo`, ou
    `conda install -c conda-forge -c bioconda clustalo` (Bioconda n'a pas de version Windows ; un
    Clustal Omega installé dans WSL n'est pas visible d'`Alignea.exe`) ;
  - `Alignea.exe` : [binaire officiel 1.2.2 archivé par archive.org](https://web.archive.org/web/20251130102705id_/http://www.clustal.org/omega/clustal-omega-1.2.2-win64.zip),
    à décompresser tel quel dans `dist\Alignea\tools\`. C'est la copie d'avant le transfert, inchangée
    entre les captures de 2017 et de 2025, mais l'exécutable n'est pas signé. Vérifie d'abord le
    SHA-256 du zip avec `Get-FileHash` :
    `AD347F21B9445686D32F61A9AAE12B280D16FCCD01449FEDFBA8F2586EF8DD4A`.
- **MAFFT** : décompresser la version Windows (« all-in-one ») de
  <https://mafft.cbrc.jp/alignment/software/windows.html> dans `tools\` : Alignea utilise
  `mafft.bat`.

## 4. Ce qui diffère de Linux

- **Cache** (FASTA téléchargés, scénarios) : `%LOCALAPPDATA%\Alignea\cache` au lieu de
  `~/.cache/alignea`.
- **Réglages** (e-mail NCBI, thème, tailles des fenêtres) : registre Windows,
  `HKEY_CURRENT_USER\Software\Alignea` (QSettings).
- **Discord** (Rich Presence) : connexion directe à Discord pour Windows, sans le pont
  socat/npiperelay de `lancer.sh`. Si Discord n'est pas lancé, rien ne s'affiche et
  Alignea fonctionne normalement.
- Le **bot Discord** (`bot/`) n'est pas inclus dans l'application.

## 5. Problèmes courants

**« Windows a protégé votre ordinateur » (SmartScreen).** L'exécutable n'est pas signé.
Cliquer sur « Informations complémentaires », puis « Exécuter quand même ». Pour un zip
téléchargé : clic droit sur le zip > Propriétés > cocher « Débloquer » *avant* de le
décompresser.

**L'antivirus supprime ou bloque `Alignea.exe`.** Faux positif fréquent avec PyInstaller
(le mode onedir et l'absence d'UPX les limitent déjà). Restaurer le fichier depuis la
quarantaine de Windows Defender (Sécurité Windows > Protection contre les virus > Historique
de protection) et ajouter une exclusion pour le dossier `dist\Alignea`. Le signaler comme faux
positif à Microsoft : <https://www.microsoft.com/wdsi/filesubmission>.

**Rien ne s'affiche au lancement.** L'application n'a pas de console. Lancer depuis PowerShell :

```powershell
.\dist\Alignea\Alignea.exe --auto-verification rapport.txt; Get-Content rapport.txt
```

Chaque ligne `[ECHEC]` donne l'erreur complète.

**« qt.qpa.plugin: Could not find the Qt platform plugin "windows" » ou DLL Qt manquante.**
- Vérifier que le dossier `_internal\PySide6\plugins\platforms\qwindows.dll` existe.
- Ne pas déplacer `Alignea.exe` hors de `dist\Alignea`.
- Installer le *Microsoft Visual C++ Redistributable* 2015-2022 (x64) :
  <https://aka.ms/vs/17/release/vc_redist.x64.exe>.
- Reconstruire avec `-Propre`.
- Le chemin du dossier doit rester court et sans caractères exotiques : préférer
  `C:\Users\<toi>\alignea-build` à un dossier OneDrive synchronisé.

**`pip` échoue sur une version figée de `requirements.txt`.** La version de Python est trop
récente pour une roue précompilée : installer Python 3.12 et reconstruire avec `-Propre`.

**Le script refuse de s'exécuter (« l'exécution de scripts est désactivée »).** Passer par
`powershell -ExecutionPolicy Bypass -File .\build_windows.ps1`, qui ne modifie pas la
politique du système.
