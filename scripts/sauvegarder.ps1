# Sauvegarde salledispo.db, meme si l'application tourne. Fichier en ASCII.
#   powershell -ExecutionPolicy Bypass -File .\scripts\sauvegarder.ps1
param(
    [string]$Dossier = "",
    [ValidateRange(1, 1000)][int]$Conserver = 14
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"
$Racine = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Racine "venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "Lancez d'abord scripts\installer.ps1." -ForegroundColor Red
    exit 1
}
if ($Dossier -eq "") { $Dossier = Join-Path $Racine "sauvegardes" }

& $Python (Join-Path $Racine "scripts\sauvegarder.py") $Dossier $Conserver
exit $LASTEXITCODE
