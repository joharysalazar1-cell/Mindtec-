# Loads the transcriber command into the current PowerShell session.
function global:transcribir-audios {
    $taskLauncher = Join-Path $env:USERPROFILE '.codex\skills\transcribir-audios\scripts\ejecutar.py'
    if (-not (Test-Path -LiteralPath $taskLauncher -PathType Leaf)) {
        throw "Transcriber launcher not found: $taskLauncher"
    }
    $taskPython = (Get-Command python -CommandType Application -ErrorAction Stop).Source
    & $taskPython $taskLauncher @args
    if ($LASTEXITCODE -ne 0) {
        throw "Transcriber exited with code $LASTEXITCODE. Review the preceding output."
    }
}