# Recrea el acceso directo "Fluidez3d" en el Escritorio apuntando al lanzador.
# Uso:  boton derecho sobre este archivo > "Ejecutar con PowerShell"
#       o en una terminal:  powershell -ExecutionPolicy Bypass -File crear_acceso_directo.ps1

$repo    = Split-Path -Parent $MyInvocation.MyCommand.Definition
$target  = Join-Path $repo "Iniciar_Fluidez3d.bat"
$desktop = [Environment]::GetFolderPath("Desktop")
$lnk     = Join-Path $desktop "Fluidez3d.lnk"

if (-not (Test-Path $target)) {
    Write-Host "No se encontro Iniciar_Fluidez3d.bat en $repo" -ForegroundColor Red
    Write-Host "Asegurate de haber hecho 'git pull origin main' primero." -ForegroundColor Yellow
    exit 1
}

$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath       = $target
$sc.WorkingDirectory = $repo
$sc.WindowStyle      = 7          # ventana minimizada
$sc.Description      = "Fluidez3d - Cotizador"

$ico = Join-Path $repo "static\logo.ico"
if (Test-Path $ico) { $sc.IconLocation = $ico }

$sc.Save()

Write-Host ""
Write-Host "Acceso directo creado/actualizado:" -ForegroundColor Green
Write-Host "  $lnk"
Write-Host "Ya podes abrir Fluidez3d (v2.1.0) con doble clic desde el Escritorio."
Write-Host ""
