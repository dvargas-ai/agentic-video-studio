# Muestra el avance del render de un episodio (Ctrl+C para salir).
#   .\progreso.ps1 <carpeta_episodio> [modo]      modo: preview | final | animatic
param([string]$Ep = (Get-Location).Path, [string]$Modo = 'preview', [int]$Total = 1355)
$dir = Join-Path $Ep "render\$Modo"
$inicio = Get-Date
while ($true) {
    $f = @(Get-ChildItem "$dir\*.png" -ErrorAction SilentlyContinue | Where-Object Length -gt 1000 | Sort-Object LastWriteTime)
    $n = $f.Count
    $pct = [math]::Round(100 * $n / $Total, 1)
    $resta = ''
    if ($n -gt 10) {
        $seg = ($f[-1].LastWriteTime - $f[[math]::Max(0, $n - 40)].LastWriteTime).TotalSeconds / [math]::Min(39, $n - 1)
        $min = [math]::Round(($Total - $n) * $seg / 60)
        $resta = "  |  $([math]::Round($seg, 1)) s/fotograma  |  faltan ~$min min"
    }
    $barra = ('#' * [int]($pct / 2.5)).PadRight(40, '.')
    Write-Host -NoNewline "`r[$barra] $n / $Total ($pct %)$resta        "
    if ($n -ge $Total) { Write-Host "`nRender terminado."; break }
    Start-Sleep 5
}
