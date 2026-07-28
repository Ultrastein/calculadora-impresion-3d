# Crea un acceso directo a Fluidez3d.exe en el Escritorio.
$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'dist\Fluidez3d\Fluidez3d.exe'
if (-not (Test-Path $exe)) {
    Write-Host "No se encontro $exe. Corriste construir_exe.bat primero?"
    exit 1
}
$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desktop 'Fluidez3d.lnk'
$WshShell = New-Object -ComObject WScript.Shell
$sc = $WshShell.CreateShortcut($lnk)
$sc.TargetPath = $exe
$sc.WorkingDirectory = Split-Path $exe
$sc.IconLocation = $exe
$sc.Description = 'Fluidez3d - Calculadora de Impresion 3D'
$sc.Save()
Write-Host "Acceso directo creado en: $lnk"
