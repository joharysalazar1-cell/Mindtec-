$ErrorActionPreference = 'Stop'
$taskRegistration = Join-Path $PSScriptRoot 'Registrar-TranscribirAudios.ps1'
if (-not (Test-Path -LiteralPath $taskRegistration -PathType Leaf)) { throw 'Falta Registrar-TranscribirAudios.ps1 junto al instalador.' }
$taskProfile = $PROFILE.CurrentUserAllHosts
$taskFolder = Split-Path -Parent $taskProfile
if (-not (Test-Path -LiteralPath $taskFolder)) { New-Item -ItemType Directory -Path $taskFolder -Force | Out-Null }
$taskLine = ". '" + $taskRegistration.Replace("'", "''") + "'"
$taskOriginal = if (Test-Path -LiteralPath $taskProfile) { [IO.File]::ReadAllText($taskProfile) } else { '' }
if (-not $taskOriginal.Contains($taskLine)) {
    if (Test-Path -LiteralPath $taskProfile) {
        Copy-Item -LiteralPath $taskProfile -Destination ($taskProfile + '.backup-' + (Get-Date -Format 'yyyyMMddHHmmss'))
    }
    $taskUpdated = $taskOriginal + [Environment]::NewLine + '# Comando local de transcripcion SAGUAPAC' + [Environment]::NewLine + $taskLine + [Environment]::NewLine
    [IO.File]::WriteAllText($taskProfile, $taskUpdated, [Text.UTF8Encoding]::new($true))
}
. $taskRegistration
Get-Command transcribir-audios | Format-Table Name,CommandType
Write-Host "Registrado en: $taskProfile"
Write-Host 'Disponible en esta terminal y en las nuevas ventanas de esta version de PowerShell.'
Write-Host 'Uso: transcribir-audios "CARPETA_AUDIO" --salida "CARPETA_SALIDA"'
