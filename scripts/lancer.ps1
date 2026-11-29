# Lance SalleDispo avec waitress sur 127.0.0.1:5001. Fichier en ASCII.
#   powershell -ExecutionPolicy Bypass -File .\scripts\lancer.ps1
# -TestLocal : autorise la connexion en HTTP sur cette machine, sans Tailscale Serve.
# -Port      : autre port que 5001.
# Arret : Ctrl+C. Journaux : logs\salledispo.log
param(
    [int]$Port = 5001,
    [switch]$TestLocal
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"
$Racine = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Racine "venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python) -or -not (Test-Path -LiteralPath (Join-Path $Racine "secrets.env"))) {
    Write-Host "Lancez d'abord scripts\installer.ps1." -ForegroundColor Red
    exit 1
}

Set-Location -LiteralPath $Racine
# Variables limitees a ce processus.
$env:HOST = "127.0.0.1"
$env:PORT = "$Port"
$env:COOKIE_SECURE = if ($TestLocal) { "false" } else { "true" }
if ($TestLocal) { Write-Host "Mode test local : cookies non Secure." -ForegroundColor Yellow }

& $Python (Join-Path $Racine "serveur.py")
exit $LASTEXITCODE
