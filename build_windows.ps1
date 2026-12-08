<#
.SYNOPSIS
  Construit Alignea pour Windows avec PyInstaller : dist\Alignea\Alignea.exe (mode onedir).

.DESCRIPTION
  1. crée un environnement virtuel Windows (.venv-win) s'il n'existe pas ;
  2. y installe requirements.txt et PyInstaller ;
  3. lance PyInstaller avec alignea.spec ;
  4. lance Alignea.exe --auto-verification et affiche le rapport (sauf -SansVerification).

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
