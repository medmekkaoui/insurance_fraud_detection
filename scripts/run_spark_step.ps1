param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('migrate', 'bronze', 'silver', 'train-model', 'gold')]
    [string]$Step,

    [string]$JavaHome,

    [string]$HadoopHome,

    [string]$StorageRoot = 's3a://insurance-fraud-data',

    [string]$MavenRepository = 'https://repo.maven.apache.org/maven2/',

    [string]$BronzeCheckpoint,

    [string]$SilverCheckpoint,

    [ValidateSet('earliest', 'latest')]
    [string]$StartingOffsets = 'earliest',

    [string]$Topic = 'insurance-claims'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot

function Get-JavaMajorVersion([string]$HomePath) {
    $javaExe = Join-Path $HomePath 'bin\java.exe'
    if (-not (Test-Path -LiteralPath $javaExe)) { return $null }
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { $versionOutput = (& $javaExe -version 2>&1 | Out-String) }
    finally { $ErrorActionPreference = $previousPreference }
    if ($versionOutput -match 'version "(?<major>\d+)') {
        return [int]$Matches.major
    }
    return $null
}

$candidates = [System.Collections.Generic.List[string]]::new()
if ($JavaHome) { $candidates.Add($JavaHome) }
if ($env:JAVA_HOME) { $candidates.Add($env:JAVA_HOME) }

$javaCommand = Get-Command java.exe -ErrorAction SilentlyContinue
if ($javaCommand -and $javaCommand.Source) {
    $candidates.Add((Split-Path -Parent (Split-Path -Parent $javaCommand.Source)))
}

foreach ($root in @(
    'C:\Program Files\Eclipse Adoptium',
    'C:\Program Files\Microsoft',
    'C:\Program Files\Java',
    'C:\Program Files\Zulu',
    'C:\Program Files\Amazon Corretto',
    "$env:LOCALAPPDATA\Programs\Eclipse Adoptium",
    "$env:LOCALAPPDATA\Programs\Microsoft"
)) {
    if (Test-Path -LiteralPath $root) {
        Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match 'jdk|java' } |
            ForEach-Object { $candidates.Add($_.FullName) }
    }
}

$selectedJava = $null
$foundVersions = [System.Collections.Generic.List[string]]::new()
foreach ($candidate in ($candidates | Select-Object -Unique)) {
    $major = Get-JavaMajorVersion $candidate
    if ($null -ne $major) {
        $foundVersions.Add("$candidate (Java $major)")
        if ($major -in @(17, 21) -and -not $selectedJava) {
            $selectedJava = $candidate
        }
    }
}

if (-not $selectedJava) {
    [Console]::Error.WriteLine("Aucun JDK 17 ou 21 n'a Ã©tÃ© trouvÃ©. JDK dÃ©tectÃ©s : $($foundVersions -join '; '). Installe un JDK 17/21, puis relance ce script.")
    exit 2
}

$hadoopCandidates = [System.Collections.Generic.List[string]]::new()
if ($HadoopHome) { $hadoopCandidates.Add($HadoopHome) }
if ($env:HADOOP_HOME) { $hadoopCandidates.Add($env:HADOOP_HOME) }
$projectHadoop = Join-Path $repoRoot '.tools\hadoop-3.4.1'
if (Test-Path -LiteralPath $projectHadoop) { $hadoopCandidates.Add($projectHadoop) }
foreach ($candidate in $hadoopCandidates) {
    if ((Test-Path -LiteralPath (Join-Path $candidate 'bin\winutils.exe')) -and
        (Test-Path -LiteralPath (Join-Path $candidate 'bin\hadoop.dll'))) {
        $env:HADOOP_HOME = $candidate
        break
    }
}
if (-not $env:HADOOP_HOME -or
    -not (Test-Path -LiteralPath (Join-Path $env:HADOOP_HOME 'bin\winutils.exe')) -or
    -not (Test-Path -LiteralPath (Join-Path $env:HADOOP_HOME 'bin\hadoop.dll'))) {
    [Console]::Error.WriteLine('Fichiers natifs Hadoop manquants. HADOOP_HOME\bin doit contenir winutils.exe et hadoop.dll (hdfs.dll est aussi fourni). Voir docs/windows_spark_prerequisites.md.')
    exit 2
}

$env:JAVA_HOME = $selectedJava
$hadoopBin = Join-Path $env:HADOOP_HOME 'bin'
$env:Path = "$hadoopBin;$(Join-Path $selectedJava 'bin');$env:Path"
$env:HADOOP_HOME = (Resolve-Path -LiteralPath $env:HADOOP_HOME).Path
$pythonCommand = Get-Command python.exe -ErrorAction Stop
$env:PYSPARK_PYTHON = $pythonCommand.Source
$env:PYSPARK_DRIVER_PYTHON = $pythonCommand.Source
Write-Host "Java: $selectedJava"
Write-Host "Hadoop helper: $env:HADOOP_HOME"
Write-Host "Lakehouse: $StorageRoot"
$env:LAKEHOUSE_ROOT = $StorageRoot

Push-Location $repoRoot
try {
    $pysparkRoot = (& $pythonCommand.Source -c "import os, pyspark; print(os.path.dirname(pyspark.__file__))" | Select-Object -Last 1).Trim()
    $sparkSubmit = Join-Path $pysparkRoot 'bin\spark-submit.cmd'
    if (-not (Test-Path -LiteralPath $sparkSubmit)) {
        throw "spark-submit.cmd introuvable dans l'installation PySpark: $pysparkRoot"
    }

    $moduleArgs = @()
    $module = $null
    $packages = @(
        'io.delta:delta-spark_2.13:4.0.1',
        'org.apache.hadoop:hadoop-aws:3.4.1'
    )
    if ($Step -eq 'migrate') {
        $module = 'spark.batch.migrate_local_delta_to_silo'
    }
    elseif ($Step -eq 'bronze') {
        $module = 'spark.streaming.claims_stream'
        $packages += 'org.apache.spark:spark-sql-kafka-0-10_2.13:4.0.1'
        $moduleArgs = @('--once', '--starting-offsets', $StartingOffsets, '--topic', $Topic)
        if ($BronzeCheckpoint) {
            $moduleArgs += @('--checkpoint', $BronzeCheckpoint)
        }
    }
    elseif ($Step -eq 'silver') {
        $module = 'spark.streaming.bronze_to_silver'
        $moduleArgs = @('--once')
        if ($SilverCheckpoint) {
            $moduleArgs += @('--checkpoint', $SilverCheckpoint)
        }
    }
    elseif ($Step -eq 'train-model') {
        $module = 'spark.ml.train_fraud_model'
    }
    else {
        $module = 'spark.batch.silver_to_gold'
    }

    $ivyDirectory = (Join-Path $repoRoot '.tools\ivy').Replace('\', '/')
    $moduleRunner = Join-Path $PSScriptRoot 'run_spark_module.py'
    $submitArgs = @(
        '--master', 'local[*]',
        '--packages', ($packages -join ','),
        '--repositories', $MavenRepository,
        '--conf', "spark.jars.ivy=$ivyDirectory",
        $moduleRunner, $module
    ) + $moduleArgs
    & $sparkSubmit @submitArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}


