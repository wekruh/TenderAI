param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$Connections = @(Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
if ($Connections.Count -ne 1) { throw "No unique loopback listener on port $Port" }
$Process = Get-CimInstance Win32_Process -Filter "ProcessId=$($Connections[0].OwningProcess)"
if (-not $Process -or $Process.CommandLine -notmatch '-m\s+scripts\.uk_review_ui(?:\s|$)') {
    throw 'The listener is not the TenderAI UK review server'
}
Stop-Process -Id $Process.ProcessId
Write-Output "Stopped UK review server on port $Port"
