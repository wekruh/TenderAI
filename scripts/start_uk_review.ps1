param(
    [string]$Manifest = "",
    [string]$Suggestions = "",
    [string]$Database = "$env:LOCALAPPDATA\TenderAI-v7-data\uk-human-reviews.sqlite",
    [int]$Port = 8765,
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Data = "$env:LOCALAPPDATA\TenderAI-v7-data"
if (-not $Manifest) {
    $Queue = "$Data\uk-human-review-24-v3.jsonl"
    $Proposals = "$Data\uk-human-suggestions-24-v3.jsonl"
    if ((Test-Path -LiteralPath $Queue) -and (Test-Path -LiteralPath $Proposals)) {
        $Manifest = $Queue
        if (-not $Suggestions) { $Suggestions = $Proposals }
    } else {
        $Manifest = "$Data\uk-blind-review-155.jsonl"
    }
}
$Arguments = @("-m", "scripts.uk_review_ui", "--manifest", $Manifest, "--db", $Database, "--port", "$Port")
if ($Suggestions) { $Arguments += @("--suggestions", $Suggestions) }
Push-Location $Root
try {
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Review server exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
