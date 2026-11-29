# Installation de SalleDispo sous Windows 11. Fichier volontairement en ASCII.
# Usage, depuis le dossier du projet :
#   powershell -ExecutionPolicy Bypass -File .\scripts\installer.ps1
# Ne modifie aucun reglage de Windows ni de Tailscale. N'ecrase aucun fichier .env.
param(
    # URL affichee dans les e-mails, ex. https://mon-pc.mon-tailnet.ts.net
    [string]$UrlPublique = "http://127.0.0.1:5001",
    # A utiliser seulement si une base existe et que l'ancienne cle est perdue.
    [switch]$NouvelleCle
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"
$Racine = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Racine

function Arreter([string]$Message) {
    Write-Host "ERREUR : $Message" -ForegroundColor Red
    exit 1
}

function Verifier([string]$Etape) {
    if ($LASTEXITCODE -ne 0) { Arreter "$Etape a echoue (code $LASTEXITCODE)." }
}

Write-Host "1/5 Python et environnement virtuel"
$Python = Join-Path $Racine "venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { $Lanceur = "py"; $Prefixe = @("-3") }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { $Lanceur = "python"; $Prefixe = @() }
    else { Arreter "Python introuvable. Installez Python 3.12 ou plus recent depuis python.org." }
    & $Lanceur @Prefixe -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)"
    if ($LASTEXITCODE -ne 0) { Arreter "Python 3.12 ou plus recent est necessaire." }
    & $Lanceur @Prefixe -m venv (Join-Path $Racine "venv")
    Verifier "La creation du venv"
}

Write-Host "2/5 Dependances"
& $Python -m pip install --disable-pip-version-check -r (Join-Path $Racine "requirements.txt")
Verifier "L'installation des dependances"

Write-Host "3/5 Fichiers de configuration"
$Secrets = Join-Path $Racine "secrets.env"
$Base = Join-Path $Racine "salledispo.db"
if (Test-Path -LiteralPath $Secrets) {
    Write-Host "  secrets.env existe : conserve."
    if (-not (Select-String -LiteralPath $Secrets -Pattern '^\s*FLASK_SECRET_KEY\s*=\s*\S+' -Quiet)) {
        Arreter "FLASK_SECRET_KEY est vide dans secrets.env. Renseignez-la."
    }
} else {
    if ((Test-Path -LiteralPath $Base) -and (-not $NouvelleCle)) {
        Arreter ("Une base existe mais pas secrets.env. Copiez l'ancien secrets.env : sa cle dechiffre les URL ICS. " +
                 "Si elle est perdue, relancez avec -NouvelleCle puis ressaisissez les URL ICS.")
    }
    $Cle = & $Python -c "import secrets; print(secrets.token_hex(32))"
    Verifier "La generation de la cle"
    Set-Content -LiteralPath $Secrets -Encoding Ascii -Value @("FLASK_SECRET_KEY=$Cle", "SMTP_PASSWORD=")
    Write-Host "  secrets.env cree. Conservez-en une copie en lieu sur."
}
$Mail = Join-Path $Racine "mail.env"
if (Test-Path -LiteralPath $Mail) {
    Write-Host "  mail.env existe : conserve."
} else {
    Set-Content -LiteralPath $Mail -Encoding Ascii -Value @(
        "EMAIL_ENABLED=false", "APP_BASE_URL=$UrlPublique", "SMTP_HOST=", "SMTP_PORT=587",
        "SMTP_USER=", "SMTP_FROM=", "SMTP_TLS=true", "SMTP_SSL=false")
    Write-Host "  mail.env cree (e-mails desactives)."
}

Write-Host "4/5 Base de donnees"
& $Python (Join-Path $Racine "database.py")
Verifier "L'initialisation de la base"

Write-Host "5/5 Compte super-admin"
& $Python (Join-Path $Racine "scripts\creer_admin.py")
Verifier "La creation du compte super-admin"

Write-Host ""
Write-Host "Installation terminee. Pour lancer :" -ForegroundColor Green
Write-Host "  powershell -ExecutionPolicy Bypass -File .\scripts\lancer.ps1"
