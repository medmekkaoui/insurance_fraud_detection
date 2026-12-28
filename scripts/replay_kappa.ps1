param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$ReplayId,
    [string]$Topic = 'claims-cdc.insurance.claims',
    [string]$StorageRoot = 's3a://insurance-fraud-data'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$replayRoot = "$($StorageRoot.TrimEnd('/'))/replays/$ReplayId"
$bronzeCheckpoint = Join-Path $repoRoot "data\reprocessing\$ReplayId\bronze"
$silverCheckpoint = Join-Path $repoRoot "data\reprocessing\$ReplayId\silver"

function Invoke-ReplaySparkStep([string]$Step, [string[]]$ExtraArgs = @()) {
    $arguments = @(
        '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
        '-File', (Join-Path $PSScriptRoot 'run_spark_step.ps1'),
        '-Step', $Step, '-StorageRoot', $replayRoot
    ) + $ExtraArgs
    & powershell.exe @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Spark step '$Step' failed with exit code $LASTEXITCODE"
    }
}

try {
    Write-Host "Rejeu Kafka depuis earliest vers $replayRoot"
    Invoke-ReplaySparkStep 'bronze' @(
        '-Topic', $Topic, '-StartingOffsets', 'earliest',
        '-BronzeCheckpoint', $bronzeCheckpoint
    )
    Invoke-ReplaySparkStep 'silver' @('-SilverCheckpoint', $silverCheckpoint)
    Invoke-ReplaySparkStep 'train-model'
    Invoke-ReplaySparkStep 'gold'
}
catch {
    Write-Error $_
    exit 1
}
