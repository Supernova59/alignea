<#
.SYNOPSIS
  Construit Alignea pour Windows avec PyInstaller : dist\Alignea\Alignea.exe (mode onedir).

.DESCRIPTION
  1. crée un environnement virtuel Windows (.venv-win) s'il n'existe pas ;
  2. y installe requirements.txt et PyInstaller ;
  3. lance PyInstaller avec alignea.spec ;
  4. ajoute MUSCLE (alignement multiple) dans dist\Alignea\tools\muscle, SHA-256 vérifié ;
  5. lance Alignea.exe --auto-verification et affiche le rapport (sauf -SansVerification).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\build_windows.ps1
  powershell -ExecutionPolicy Bypass -File .\build_windows.ps1 -Propre
  powershell -ExecutionPolicy Bypass -File .\build_windows.ps1 -Python "C:\Python312\python.exe"
#>
param(
    [string]$Python = "",          # interpréteur à utiliser pour créer le venv (défaut : py -3, puis python)
    [switch]$Propre,               # supprime build\, dist\ et .venv-win\ avant de construire
    [switch]$SansVerification      # ne lance pas Alignea.exe --auto-verification à la fin
)

$ErrorActionPreference = "Stop"
$VersionPyInstaller = "6.21.0"
# MUSCLE 5.3, publication officielle : toute différence fait échouer la construction.
# En changeant de version, changer aussi le commit des sources dans .github/workflows/release.yml.
$Muscle = @(
    @{ Nom = "muscle.exe"
       Url = "https://github.com/rcedgar/muscle/releases/download/v5.3/muscle-win64.v5.3.exe"
       Sha256 = "A86637DB99DEB3EFA1CB6762C4E3160CA33644608270EB167E4214F1F9409711" },
    @{ Nom = "LICENSE"
       Url = "https://raw.githubusercontent.com/rcedgar/muscle/2cf9d33078c9a85697e38a6f3ad827e6862420df/LICENSE"
       Sha256 = "3972DC9744F6499F0F9B2DBF76696F2AE7AD8AF9B23DDE66D6AF86C9DFB36986" }
)
Set-Location -Path $PSScriptRoot

function Etape($texte) { Write-Host "`n=== $texte" -ForegroundColor Cyan }
function Verifier-Code($quoi) {
    # les commandes natives ne déclenchent pas $ErrorActionPreference : vérifier le code retour
    if ($LASTEXITCODE -ne 0) { throw "$quoi a échoué (code $LASTEXITCODE)" }
}

$venv = Join-Path $PSScriptRoot ".venv-win"
$py = Join-Path $venv "Scripts\python.exe"

if ($Propre) {
    Etape "Nettoyage (build, dist, .venv-win)"
    foreach ($d in "build", "dist", ".venv-win") {
        if (Test-Path $d) { Remove-Item -Recurse -Force $d }
    }
}

if (-not (Test-Path $py)) {
    Etape "Création de l'environnement virtuel $venv"
    if ($Python) {
        & $Python -m venv $venv
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv $venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv $venv
    } else {
        throw "Python pour Windows introuvable : installe-le (winget install Python.Python.3.12), voir docs\windows.md"
    }
    Verifier-Code "la création du venv"
}

$version = & $py -c "import sys; print('%d.%d' % sys.version_info[:2])"
Write-Host "Python du venv : $version ($py)"
if ([version]$version -lt [version]"3.10" -or [version]$version -ge [version]"3.14") {
    Write-Warning "Alignea est testé avec Python 3.10 à 3.13 ; les versions figées de requirements.txt peuvent manquer pour $version."
}

Etape "Installation des dépendances (requirements.txt + PyInstaller $VersionPyInstaller)"
& $py -m pip install --upgrade pip
Verifier-Code "la mise à jour de pip"
& $py -m pip install -r requirements.txt "pyinstaller==$VersionPyInstaller"
Verifier-Code "l'installation des dépendances"

Etape "Construction avec PyInstaller"
& $py -m PyInstaller --noconfirm --clean alignea.spec
Verifier-Code "PyInstaller"

$exe = Join-Path $PSScriptRoot "dist\Alignea\Alignea.exe"
if (-not (Test-Path $exe)) { throw "Alignea.exe introuvable après la construction : $exe" }

Etape "MUSCLE (alignement multiple)"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "SilentlyContinue"    # barre de progression très lente sous PowerShell 5
$dossierMuscle = Join-Path $PSScriptRoot "dist\Alignea\tools\muscle"
New-Item -ItemType Directory -Force $dossierMuscle | Out-Null
foreach ($f in $Muscle) {
    $cible = Join-Path $dossierMuscle $f.Nom
    Invoke-WebRequest -UseBasicParsing -Uri $f.Url -OutFile $cible
    $hash = (Get-FileHash $cible -Algorithm SHA256).Hash
    if ($hash -ne $f.Sha256) {
        Remove-Item $cible
        throw "SHA-256 inattendu pour $($f.Url) : $hash au lieu de $($f.Sha256)"
    }
    Write-Host "$($f.Nom) : SHA-256 conforme"
}
# muscle.exe a besoin du moteur OpenMP de Visual C++, absent d'un Windows neuf
$vcomp = Join-Path $env:SystemRoot "System32\vcomp140.dll"
if (-not (Test-Path $vcomp)) { throw "vcomp140.dll introuvable : installe le Visual C++ Redistributable x64 (https://aka.ms/vs/17/release/vc_redist.x64.exe)" }
$signature = Get-AuthenticodeSignature $vcomp
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch "O=Microsoft Corporation") {
    throw "vcomp140.dll : signature Microsoft absente ou invalide ($($signature.Status))"
}
Copy-Item $vcomp $dossierMuscle

if (-not $SansVerification) {
    Etape "Auto-vérification d'Alignea.exe"
    $rapport = Join-Path $PSScriptRoot "dist\verification.txt"
    if (Test-Path $rapport) { Remove-Item $rapport }
    $proc = Start-Process -FilePath $exe -ArgumentList "--auto-verification", "`"$rapport`"" -PassThru
    if (-not $proc.WaitForExit(120000)) {
        $proc.Kill()
        throw "Alignea.exe ne s'est pas terminé en 2 minutes (fenêtre d'erreur ouverte ?)"
    }
    if (Test-Path $rapport) { Get-Content $rapport -Encoding UTF8 | Write-Host }
    else { Write-Warning "Aucun rapport écrit : Alignea.exe a échoué avant de démarrer (code $($proc.ExitCode))." }
    if ($proc.ExitCode -ne 0) { throw "auto-vérification en échec (code $($proc.ExitCode)) : voir le rapport ci-dessus" }
}

Etape "Terminé"
Write-Host "Application : $exe" -ForegroundColor Green
Write-Host "Pour la distribuer, copie (ou zippe) tout le dossier dist\Alignea, pas seulement l'exe."
