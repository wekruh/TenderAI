param(
    [string]$State = "$env:LOCALAPPDATA\TenderAI-live-demo-state",
    [int]$Port = 8501,
    [switch]$Cpu,
    [switch]$AdditionalTools
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = $env:LOCALAPPDATA
$python = "$local\TenderAI-v5\venv\Scripts\python.exe"
$appPackages = "$local\TenderAI-app-check311\Lib\site-packages"
$retrievalPackages = "$local\TenderAI-retrieval-deps"
$base = "$local\TenderAI-v8\sharded\aa8e72537993ba99e69dfaafa59ed015b17504d1"
$adapter = "$local\TenderAI-v5\full-retry\adapter"
$retrievalCache = "$local\TenderAI-retrieval-models"
$embedding = "$local\TenderAI-retrieval-models\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
$crossEncoder = "$retrievalCache\models--cross-encoder--ms-marco-MiniLM-L-6-v2"
$source = "$local\TenderAI-final-rehearsal\demo-state-9docs"
foreach ($path in @($python, $appPackages, $retrievalPackages, $base, $adapter, $embedding, $crossEncoder)) {
    if (-not (Test-Path -LiteralPath $path)) { throw "Local file not found: $path" }
}
if (-not (Test-Path -LiteralPath "$State\data\processed\tenderai.sqlite")) {
    if (Test-Path -LiteralPath $State) { throw "Incomplete demo state directory is preserved: $State" }
    Copy-Item -LiteralPath $source -Destination $State -Recurse
}
$settings = @{
    PYTHONPATH = "$appPackages;$retrievalPackages"
    PYTHONUTF8 = '1'
    OMP_NUM_THREADS = '1'
    MKL_NUM_THREADS = '1'
    OPENBLAS_NUM_THREADS = '1'
    HF_HUB_OFFLINE = '1'
    TRANSFORMERS_OFFLINE = '1'
    HF_HUB_CACHE = $retrievalCache
    TVM_FFI_DISABLE_TORCH_C_DLPACK = '1'
    TOKENIZERS_PARALLELISM = 'false'
    TENDERAI_UPLOAD_DIR = "$State\uploads"
    TENDERAI_ADDITIONAL_TOOLS = $(if ($AdditionalTools) { '1' } else { '0' })
}
$keys = @($settings.Keys) + @('CUDA_VISIBLE_DEVICES', 'TENDERAI_SCOPED_ONLY', 'TENDERAI_DEMO_NF4')
$previous = @{}
foreach ($key in $keys) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
    if ($settings.ContainsKey($key)) {
        [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process')
    } else {
        [Environment]::SetEnvironmentVariable($key, $null, 'Process')
    }
}
if ($Cpu) {
    [Environment]::SetEnvironmentVariable('CUDA_VISIBLE_DEVICES', '-1', 'Process')
    [Environment]::SetEnvironmentVariable('TENDERAI_SCOPED_ONLY', '1', 'Process')
} else {
    [Environment]::SetEnvironmentVariable('TENDERAI_DEMO_NF4', '1', 'Process')
}
Push-Location $root
try {
    if (-not $Cpu) {
        & $python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"
        if ($LASTEXITCODE -ne 0) { throw 'CUDA GPU not found; use -Cpu for the CPU demo.' }
    }
    & $python scripts/launch_offline_demo.py --state $State --base $base --adapter $adapter --embedding $embedding --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Demo failed to start (exit code $LASTEXITCODE)." }
} finally {
    Pop-Location
    foreach ($key in $keys) {
        [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
    }
}
