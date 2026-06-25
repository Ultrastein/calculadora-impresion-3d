# Abre Fluidez3d en el navegador una vez que el servidor esta listo.
# Busca un navegador real (Firefox/Chrome/Edge) porque el navegador por
# defecto del sistema puede no abrir URLs correctamente.
Start-Sleep -Seconds 3
$url = 'http://127.0.0.1:8000'
$paths = @(
  "$env:ProgramFiles\Mozilla Firefox\firefox.exe",
  "${env:ProgramFiles(x86)}\Mozilla Firefox\firefox.exe",
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$browser = $paths | Where-Object { Test-Path $_ } | Select-Object -First 1
try {
  if ($browser) { Start-Process -FilePath $browser -ArgumentList $url }
  else { Start-Process $url }
} catch {
  try { Start-Process $url } catch {}
}
