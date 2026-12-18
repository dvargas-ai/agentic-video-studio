# Rutina de episodio U2: guion + audio → video.
#   .\ep.ps1 <carpeta_episodio> <paso>
# pasos: asr · construir · animatic · preview · final · montar-animatic · montar-preview · montar-final · todo-preview
# La carpeta debe tener guion.txt y audio/voz.(mp3|wav); Claude escribe escenas.md y plan.json tras el asr.
# Si la carpeta tiene su propio constructor (ep*.py), «construir» usa ese en vez de episodio.py.
param([Parameter(Mandatory)][string]$Ep, [Parameter(Mandatory)][string]$Paso)
$ErrorActionPreference = 'Continue'      # los avisos de Blender por stderr no deben parar el paso; manda el código de salida
$blender = 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$py = if ($env:II_PYTHON) { $env:II_PYTHON } else { 'python' }   # Python 3.12 con PyAV, numpy y faster-whisper
$scripts = $PSScriptRoot
$r05 = Split-Path -Parent $scripts
$env:PYTHONPATH = Join-Path (Split-Path -Parent (Split-Path -Parent $r05)) 'Herramientas\Entorno_ASR\speech'   # Base → Universo 2 → raíz
$Ep = (Resolve-Path $Ep).Path
function Blend { (Get-ChildItem $Ep -Filter 'U2_*.blend' | Select-Object -First 1).FullName }
function Run($exe, $argv) { & $exe @argv; if ($LASTEXITCODE -ne 0) { throw "Falló: $exe $argv" } }
function Render($modo) { Run $blender @('-b', (Blend), '--disable-autoexec', '--python-exit-code', '1', '-P', (Join-Path $scripts 'render_ep.py'), '--', $modo) }
function Montar($modo) { Run $py @((Join-Path $scripts 'montar.py'), $Ep, $modo) }
switch ($Paso) {
  'asr'             { Run $py @((Join-Path $scripts 'asr.py'), $Ep) }
  'construir'       {
    $propio = Get-ChildItem $Ep -Filter 'ep*.py' | Select-Object -First 1
    $constructor = if ($propio) { $propio.FullName } else { Join-Path $scripts 'episodio.py' }
    Run $blender @('-b', (Join-Path $r05 'Universo2_Patio_r05.blend'), '--disable-autoexec', '--python-exit-code', '1', '-P', $constructor, '--', $Ep)
  }
  'animatic'        { Render 'animatic' }
  'preview'         { Render 'preview' }
  'final'           { Render 'final' }
  'rapido'          { Render 'rapido' }
  'mini'            { Render 'mini' }
  'montar-mini'     { Montar 'mini' }
  'montar-rapido'   { Montar 'rapido' }
  'montar-animatic' { Montar 'animatic' }
  'montar-preview'  { Montar 'preview' }
  'montar-final'    { Montar 'final' }
  'todo-preview'    { & $PSCommandPath $Ep construir; & $PSCommandPath $Ep preview; & $PSCommandPath $Ep montar-preview }
  default           { throw "Paso desconocido: $Paso" }
}
