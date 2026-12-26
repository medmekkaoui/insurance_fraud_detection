$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonCommand = Get-Command python.exe -ErrorAction Stop
$env:PYTHONPATH = $repoRoot
Push-Location $repoRoot
try {
    & $pythonCommand.Source -m streamlit run dashboard/app.py
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
