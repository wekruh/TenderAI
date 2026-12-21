param(
    [string]$State = "$env:LOCALAPPDATA\TenderAI-live-demo-state",
    [int]$Port = 8501
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = $env:LOCALAPPDATA
$python = "$local\TenderAI-v5\venv\Scripts\python.exe"
$appPackages = "$local\TenderAI-app-check311\Lib\site-packages"
$retrievalPackages = "$local\TenderAI-retrieval-deps"
$base = "$local\TenderAI-v8\sharded\aa8e72537993ba99e69dfaafa59ed015b17504d1"
$adapter = "$local\TenderAI-v5\full-retry\adapter"
$embedding = "$local\TenderAI-retrieval-models\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
$source = "$local\TenderAI-final-rehearsal\demo-state"
foreach ($path in @($python, $appPackages, $retrievalPackages, $base, $adapter, $embedding)) {
    if (-not (Test-Path -LiteralPath $path)) { throw "Yerel dosya bulunamadı: $path" }
}
if (-not (Test-Path -LiteralPath "$State\data\processed\tenderai.sqlite")) {
    if (Test-Path -LiteralPath $State) { throw "Eksik demo dizini korunuyor: $State" }
    Copy-Item -LiteralPath $source -Destination $State -Recurse
}
$settings = @{
    PYTHONPATH = "$appPackages;$retrievalPackages"
    PYTHONUTF8 = '1'
    CUDA_VISIBLE_DEVICES = '-1'
    OMP_NUM_THREADS = '1'
    MKL_NUM_THREADS = '1'
    OPENBLAS_NUM_THREADS = '1'
    HF_HUB_OFFLINE = '1'
    TRANSFORMERS_OFFLINE = '1'
    TOKENIZERS_PARALLELISM = 'false'
    TENDERAI_SCOPED_ONLY = '1'
    TENDERAI_UPLOAD_DIR = "$State\uploads"
}
$previous = @{}
foreach ($key in $settings.Keys) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
    [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process')
}
Push-Location $root
try {
    & $python scripts/launch_offline_demo.py --state $State --base $base --adapter $adapter --embedding $embedding --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Demo başlatılamadı (çıkış $LASTEXITCODE)." }
} finally {
    Pop-Location
    foreach ($key in $settings.Keys) {
        [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
    }
}
