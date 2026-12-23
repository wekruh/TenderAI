# TenderAI demo installer for Windows (Windows PowerShell 5.1, no administrator rights).
#
# Creates the local folders that scripts\start_demo.ps1 expects below %LOCALAPPDATA%,
# installs the pinned Python packages, downloads the pinned public models, reshards the
# pinned base model, unpacks the team assets zip and runs a final check.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_demo.ps1 [-Assets <zip>]
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_demo.ps1 -CheckOnly
#
# Every step is idempotent: a finished step is skipped on a rerun. Folders that this
# script did not create are never overwritten or deleted. Log: %LOCALAPPDATA%\TenderAI-setup\setup.log

[CmdletBinding()]
param(
    [string]$Assets,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

# ---- Pinned versions and checksums -------------------------------------------------
$Revision      = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'   # Qwen/Qwen2.5-3B-Instruct
$EmbedRevision = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'   # sentence-transformers/all-MiniLM-L6-v2
$CrossRevision = '233902d25c440f23af6f7d6e94d2946bac0bee0a'   # cross-encoder/ms-marco-MiniLM-L-6-v2
$UvVersion     = '0.12.1'
$UvZipUrl      = 'https://github.com/astral-sh/uv/releases/download/0.12.1/uv-x86_64-pc-windows-msvc.zip'
$UvZipSha256   = '8fcb0cb46e1229065e344758980924e569bef5882ef45f46fada8fb24e06b74a'
$PythonVersion = '3.11.15'
$TorchIndex    = 'https://download.pytorch.org/whl/cu128'
$AssetsName    = 'TenderAI-demo-assets.zip'
$ReleasePage   = 'https://github.com/wekruh/TenderAI/releases/tag/demo-assets-v1'

# ---- Paths (folder names must match scripts\start_demo.ps1) -------------------------
$repo        = Split-Path -Parent $PSScriptRoot
$local       = $env:LOCALAPPDATA
$setupDir    = Join-Path $local 'TenderAI-setup'
$stampDir    = Join-Path $setupDir 'stamps'
$logPath     = Join-Path $setupDir 'setup.log'
$uvExe       = Join-Path $setupDir 'uv\uv.exe'
$uvCache     = Join-Path $setupDir 'uv-cache'
$pyInstall   = Join-Path $setupDir 'python'
$downloadDir = Join-Path $setupDir ("download\" + $Revision)
$stagingDir  = Join-Path $setupDir 'assets-staging'
$v5Dir       = Join-Path $local 'TenderAI-v5'
$venvDir     = Join-Path $local 'TenderAI-v5\venv'
$venvPython  = Join-Path $local 'TenderAI-v5\venv\Scripts\python.exe'
$appRoot     = Join-Path $local 'TenderAI-app-check311'
$appDir      = Join-Path $local 'TenderAI-app-check311\Lib\site-packages'
$retrDir     = Join-Path $local 'TenderAI-retrieval-deps'
$modelCache  = Join-Path $local 'TenderAI-retrieval-models'
$v8Root      = Join-Path $local 'TenderAI-v8'
$v8Out       = Join-Path $local ('TenderAI-v8\sharded\' + $Revision)
$adapterDir  = Join-Path $local 'TenderAI-v5\full-retry\adapter'
$stateDir    = Join-Path $local 'TenderAI-final-rehearsal\demo-state-9docs'
$helper      = Join-Path $repo 'scripts\setup_demo_models.py'
$reqDir      = Join-Path $repo 'requirements-demo'
$GiB         = [double]1073741824
$ReserveGiB  = 36

$script:problems = New-Object System.Collections.ArrayList
$script:blockers = New-Object System.Collections.ArrayList
$script:stepNo = 0
$script:stepTotal = 8

function Write-Line([string]$text) { Write-Host $text }
function Add-Problem([string]$text, [bool]$blocking) {
    if ($blocking) { [void]$script:blockers.Add($text); Write-Line ("  [BLOCKER] " + $text) }
    else { [void]$script:problems.Add($text); Write-Line ("  [WARNING] " + $text) }
}
function Start-Step([string]$title) {
    $script:stepNo++
    Write-Line ''
    Write-Line ("[{0}/{1}] {2}" -f $script:stepNo, $script:stepTotal, $title)
}
function Write-Ok([string]$text) { Write-Line ("  OK: " + $text) }
function Write-Next([string]$text) { Write-Line ("  Next: " + $text) }
function Fail([string]$text) { throw ("[STEP " + $script:stepNo + "] " + $text) }

function Get-Stamp([string]$name) {
    $file = Join-Path $stampDir ($name + '.txt')
    if (Test-Path -LiteralPath $file) { return (Get-Content -LiteralPath $file -Raw).Trim() }
    return $null
}
function Set-Stamp([string]$name, [string]$value) {
    New-Item -ItemType Directory -Force -Path $stampDir | Out-Null
    Set-Content -LiteralPath (Join-Path $stampDir ($name + '.txt')) -Value $value -Encoding ASCII
}
function Test-Stamp([string]$name, [string]$value) { return ((Get-Stamp $name) -eq $value) }

# Folders the setup creates carry this marker; only marked folders may be replaced.
function New-OwnedDir([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) {
        New-Item -ItemType Directory -Force -Path $path | Out-Null
        Set-Content -LiteralPath (Join-Path $path '.tenderai-setup') -Value 'Created by scripts\setup_demo.ps1' -Encoding ASCII
    }
}
function Test-OwnedDir([string]$path) { return (Test-Path -LiteralPath (Join-Path $path '.tenderai-setup')) }

function Invoke-Native([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw ("Command failed with exit code " + $LASTEXITCODE + ": " + $exe + " " + ($arguments -join ' ')) }
}
function Invoke-Helper([string[]]$arguments) {
    Invoke-Native $venvPython (@($helper) + $arguments)
}
function Get-Sha256([string]$path) {
    return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Set-UvEnvironment {
    # Process scope only; the user's PATH and environment variables are not changed.
    $env:UV_PYTHON_INSTALL_DIR = $pyInstall
    $env:UV_CACHE_DIR = $uvCache
    $env:UV_PYTHON_BIN_DIR = (Join-Path $setupDir 'bin')   # keeps uv's python shims out of the user profile
    $env:UV_NO_CONFIG = '1'
    $env:UV_HTTP_TIMEOUT = '120'
}
function Set-DemoEnvironment {
    $env:PYTHONPATH = "$appDir;$retrDir"
    $env:PYTHONUTF8 = '1'
    $env:OMP_NUM_THREADS = '1'
    $env:MKL_NUM_THREADS = '1'
    $env:OPENBLAS_NUM_THREADS = '1'
    $env:HF_HUB_OFFLINE = '1'
    $env:TRANSFORMERS_OFFLINE = '1'
    $env:TOKENIZERS_PARALLELISM = 'false'
    $env:HF_HUB_CACHE = $modelCache
    $env:TVM_FFI_DISABLE_TORCH_C_DLPACK = '1'
}

function Find-AssetsZip {
    $candidates = @()
    if ($Assets) { $candidates += $Assets }
    $candidates += (Join-Path $repo $AssetsName)
    $candidates += (Join-Path $env:USERPROFILE ('Downloads\' + $AssetsName))
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { return (Resolve-Path -LiteralPath $c).Path }
    }
    return $null
}
function Get-ExpectedZipHash {
    $sumFile = Join-Path $repo 'scripts\demo_assets.sha256'
    if (-not (Test-Path -LiteralPath $sumFile)) { return $null }
    foreach ($line in Get-Content -LiteralPath $sumFile) {
        if ($line -match '^([0-9a-fA-F]{64})\s+\*?(.+)$' -and $matches[2].Trim() -eq $AssetsName) { return $matches[1].ToLowerInvariant() }
    }
    return $null
}
function Get-Manifest([string]$root) {
    return (Get-Content -LiteralPath (Join-Path $root 'manifest.json') -Raw | ConvertFrom-Json)
}
function Test-TreeMatchesManifest([string]$root, [string]$prefix, $manifest) {
    # True when every manifest file under $prefix exists under $root with the recorded hash.
    $count = 0
    foreach ($entry in $manifest.files) {
        $rel = [string]$entry.path
        if (-not $rel.StartsWith($prefix + '/')) { continue }
        $file = Join-Path $root ($rel.Substring($prefix.Length + 1).Replace('/', '\'))
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return $false }
        if ((Get-Sha256 $file) -ne [string]$entry.sha256) { return $false }
        $count++
    }
    return ($count -gt 0)
}

function Get-DiskNeedGiB([string]$zipPath) {
    # Estimated space still to be written, plus the demo's own reserve (the launcher stops below 35 GiB free).
    $needs = @()
    if (-not (Test-Path -LiteralPath $venvPython)) { $needs += @{ name = 'Python, uv cache and PyTorch environment'; gib = 9.0 } }
    if (-not (Test-Path -LiteralPath (Join-Path $appDir 'streamlit'))) { $needs += @{ name = 'app packages'; gib = 1.5 } }
    if (-not (Test-Path -LiteralPath (Join-Path $retrDir 'sentence_transformers'))) { $needs += @{ name = 'retrieval packages'; gib = 0.2 } }
    if (-not (Test-Path -LiteralPath (Join-Path $modelCache 'models--sentence-transformers--all-MiniLM-L6-v2'))) { $needs += @{ name = 'retrieval models'; gib = 0.3 } }
    if (-not (Test-Path -LiteralPath (Join-Path $v8Out 'reshard_manifest.json'))) { $needs += @{ name = 'Qwen download plus resharded copy'; gib = 13.0 } }
    if (-not (Test-Path -LiteralPath (Join-Path $adapterDir 'adapter_model.safetensors')) -or -not (Test-Path -LiteralPath (Join-Path $stateDir 'data\processed\tenderai.sqlite'))) {
        $zipGiB = 1.0
        if ($zipPath) { $zipGiB = [Math]::Max(0.5, ((Get-Item -LiteralPath $zipPath).Length / $GiB) * 2) }
        $needs += @{ name = 'assets unpacked'; gib = $zipGiB }
    }
    $missing = 0.0
    foreach ($n in $needs) { $missing += $n.gib }
    return [pscustomobject]@{ Total = ($ReserveGiB + $missing); Missing = $needs }
}

function Invoke-QwenDownload {
    New-OwnedDir (Join-Path $setupDir 'download')
    New-OwnedDir $downloadDir
    Invoke-Helper @('qwen', '--dest', $downloadDir)
    Set-Stamp 'qwen-download' ('qwen-' + $Revision)
    Write-Ok 'Qwen base downloaded and verified against the pinned hashes'
}

function Invoke-Check {
    Start-Step 'Check this PC (no files are changed in this step)'
    # Windows
    $os = Get-CimInstance Win32_OperatingSystem
    $is64 = [Environment]::Is64BitOperatingSystem
    if ($is64 -and [int]$os.BuildNumber -ge 10240) { Write-Ok ("Windows 10/11, 64-bit (" + $os.Caption + ", build " + $os.BuildNumber + ")") }
    else { Add-Problem ("Windows 10 or 11, 64-bit, is required (found " + $os.Caption + ").") $true }

    # GPU and CUDA driver
    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if (-not $smi) {
        Add-Problem 'nvidia-smi was not found. Install the NVIDIA driver for an NVIDIA GPU (the CPU backup needs no GPU, see docs/TEAMMATE_SETUP.md).' $true
    } else {
        $gpuLine = $null
        $gpuLines = & nvidia-smi '--query-gpu=name,memory.total' '--format=csv,noheader,nounits'
        if ($LASTEXITCODE -ne 0 -or -not $gpuLines) { Add-Problem 'nvidia-smi could not list the GPU.' $true }
        else {
            $gpuLine = @($gpuLines)[0]
            $parts = $gpuLine.Split(',') | ForEach-Object { $_.Trim() }
            $gpuName = $parts[0]; $gpuMiB = [int]$parts[1]
            if ($gpuMiB -lt 6000) { Add-Problem ("GPU " + $gpuName + " has " + $gpuMiB + " MiB; at least 6000 MiB is needed.") $true }
            elseif ($gpuMiB -lt 8000) { Add-Problem ("GPU " + $gpuName + " has " + $gpuMiB + " MiB. 8 GB is recommended; 6 GB is untested.") $false }
            else { Write-Ok ("GPU " + $gpuName + ", " + $gpuMiB + " MiB") }
        }
        $smiText = (& nvidia-smi) -join "`n"
        if ($LASTEXITCODE -ne 0) { Add-Problem 'nvidia-smi returned an error. Update the NVIDIA driver, then run the check again.' $false }
        if ($smiText -match 'CUDA (?:UMD )?Version:\s*([0-9]+\.[0-9]+)') {
            $cuda = [version]$matches[1]
            if ($cuda -lt [version]'12.8') { Add-Problem ("The NVIDIA driver supports CUDA " + $matches[1] + "; CUDA 12.8 is needed. Update the NVIDIA driver and run this check again.") $false }
            else { Write-Ok ("Driver supports CUDA " + $matches[1]) }
        } else { Add-Problem 'Could not read the CUDA version from nvidia-smi. Update the NVIDIA driver if the demo does not start.' $false }
    }

    # Memory
    $cs = Get-CimInstance Win32_ComputerSystem
    $totalGiB = [double]$cs.TotalPhysicalMemory / $GiB
    $freeGiB = [double]$os.FreePhysicalMemory / 1048576
    if ($totalGiB -lt 15) { Add-Problem ("Total RAM is " + [Math]::Round($totalGiB, 1) + " GiB; 16 GB is recommended.") $false }
    else { Write-Ok ("Total RAM " + [Math]::Round($totalGiB, 1) + " GiB") }
    if ($freeGiB -lt 5) { Add-Problem ("Free RAM is " + [Math]::Round($freeGiB, 1) + " GiB; close other programs. The demo needs 5 GiB to start.") $false }
    else { Write-Ok ("Free RAM " + [Math]::Round($freeGiB, 1) + " GiB") }

    # Disk
    $zip = Find-AssetsZip
    $need = Get-DiskNeedGiB $zip
    $drive = New-Object System.IO.DriveInfo ([IO.Path]::GetPathRoot($local))
    $freeDisk = [double]$drive.AvailableFreeSpace / $GiB
    $needText = [Math]::Round($need.Total, 1)
    if ($freeDisk -lt $need.Total) { Add-Problem ("Free disk on " + $drive.Name + " is " + [Math]::Round($freeDisk, 1) + " GiB; " + $needText + " GiB are needed (includes the 36 GiB reserve for the demo). Free disk space or use another drive.") $true }
    else { Write-Ok ("Free disk on " + $drive.Name + " " + [Math]::Round($freeDisk, 1) + " GiB; about " + $needText + " GiB needed") }
    if ($need.Missing.Count -gt 0) { Write-Line ("  Still to install: " + (($need.Missing | ForEach-Object { $_.name }) -join ', ')) }
    else { Write-Line '  Everything is already installed; the 36 GiB reserve applies.' }
    if (-not $zip) { Add-Problem ('The assets zip ' + $AssetsName + ' was not found (repository folder, Downloads, or -Assets). It is needed before the install; see docs\TEAMMATE_SETUP.md.') $false }
    else { Write-Ok ('Assets zip found: ' + $zip) }

    # Internet
    foreach ($url in @('https://pypi.org/simple/uv/', 'https://download.pytorch.org/whl/cu128/', 'https://download-r2.pytorch.org/whl/cu128/', 'https://huggingface.co/', 'https://github.com/')) {
        $reached = $false
        for ($attempt = 1; $attempt -le 3 -and -not $reached; $attempt++) {
            try { $null = Invoke-WebRequest -Uri $url -Method Head -UseBasicParsing -TimeoutSec 20; $reached = $true } catch { Start-Sleep -Seconds 5 }
        }
        if ($reached) { Write-Ok ("Internet access to " + $url) }
        else { Add-Problem ("Cannot reach " + $url + " after 3 tries. Check the internet connection, proxy and firewall, then run the check again.") $true }
    }
    return $need
}

# ---- Main ---------------------------------------------------------------------------
$transcript = $false
try {
    Write-Line 'TenderAI demo setup'
    Write-Line ('Repository: ' + $repo)
    $need = Invoke-Check
    Write-Line ''
    if ($script:blockers.Count -gt 0) {
        Write-Line ('Summary: ' + $script:blockers.Count + ' blocking problem(s), ' + $script:problems.Count + ' warning(s). Fix the blocking problems first.')
    } else {
        Write-Line ('Summary: no blocking problems, ' + $script:problems.Count + ' warning(s).')
    }
    if ($CheckOnly) {
        Write-Line 'CheckOnly: no files were changed. Run without -CheckOnly to install.'
        if ($script:blockers.Count -gt 0) { exit 1 }
        exit 0
    }
    if ($script:blockers.Count -gt 0) { throw 'Stopped because of blocking problems (see above). Nothing was installed.' }

    New-Item -ItemType Directory -Force -Path $setupDir | Out-Null
    Set-Content -LiteralPath (Join-Path $setupDir '.tenderai-setup') -Value 'Created by scripts\setup_demo.ps1' -Encoding ASCII
    New-Item -ItemType Directory -Force -Path $stampDir | Out-Null
    Start-Transcript -LiteralPath $logPath -Append -Force | Out-Null
    $transcript = $true
    Write-Line ('Log file: ' + $logPath)

    # 2. Assets zip
    Start-Step 'Find and verify the assets zip'
    $zip = Find-AssetsZip
    if (-not $zip) {
        Write-Line ('  The assets zip ' + $AssetsName + ' was not found in the repository folder, in Downloads, or at -Assets.')
        Write-Line ('  Download it from: ' + $ReleasePage)
        Write-Line ('  Then run this script again with: -Assets "<path to ' + $AssetsName + '>"')
        Write-Line '  No large download was started. Stopping here.'
        exit 2
    }
    $expected = Get-ExpectedZipHash
    if (-not $expected) { Fail 'scripts\demo_assets.sha256 has no entry for the assets zip.' }
    $actual = Get-Sha256 $zip
    if ($actual -ne $expected) { Fail ('The assets zip SHA-256 does not match scripts\demo_assets.sha256 (' + $actual + '). Download it again from ' + $ReleasePage) }
    Write-Ok ('SHA-256 verified: ' + $zip)

    # 3. uv
    Start-Step ('Get uv ' + $UvVersion + ' (pinned, checksum verified)')
    $uvStamp = 'uv-' + $UvVersion + '-' + $UvZipSha256
    if ((Test-Stamp 'uv' $uvStamp) -and (Test-Path -LiteralPath $uvExe)) {
        Write-Ok 'already installed'
    } else {
        New-OwnedDir (Join-Path $setupDir 'uv')
        $uvZipTmp = Join-Path $setupDir 'uv-download.zip'
        Invoke-WebRequest -Uri $UvZipUrl -OutFile $uvZipTmp -UseBasicParsing
        if ((Get-Sha256 $uvZipTmp) -ne $UvZipSha256) { Remove-Item -LiteralPath $uvZipTmp -Force; Fail 'uv download checksum does not match the pinned value.' }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        if (Test-Path -LiteralPath (Join-Path $setupDir 'uv-extract-tmp')) { Remove-Item -LiteralPath (Join-Path $setupDir 'uv-extract-tmp') -Recurse -Force }
        [IO.Compression.ZipFile]::ExtractToDirectory($uvZipTmp, (Join-Path $setupDir 'uv-extract-tmp'))
        Copy-Item -LiteralPath (Join-Path $setupDir 'uv-extract-tmp\uv.exe') -Destination $uvExe -Force
        Remove-Item -LiteralPath (Join-Path $setupDir 'uv-extract-tmp') -Recurse -Force
        Remove-Item -LiteralPath $uvZipTmp -Force
        Set-UvEnvironment
        $ver = (& $uvExe --version)
        if ($LASTEXITCODE -ne 0 -or $ver -notmatch [regex]::Escape($UvVersion)) { Fail ('uv did not report version ' + $UvVersion + ': ' + $ver) }
        Set-Stamp 'uv' $uvStamp
        Write-Ok $ver
    }
    Set-UvEnvironment

    # 4. Python and the model environment
    Start-Step ('Python ' + $PythonVersion + ' and the model packages (torch from the CUDA 12.8 index)')
    $modelReq = Join-Path $reqDir 'model.txt'
    $torchLine = (Get-Content -LiteralPath $modelReq | Where-Object { $_ -match '^torch==' })
    $venvStamp = 'venv-' + $PythonVersion + '-' + (Get-Sha256 $modelReq)
    if ((Test-Stamp 'venv' $venvStamp) -and (Test-Path -LiteralPath $venvPython)) {
        Write-Ok 'already installed'
    } else {
        Invoke-Native $uvExe @('python', 'install', $PythonVersion)
        $adopted = $false
        if (Test-Path -LiteralPath $venvPython) {
            & $venvPython $helper verify-pins --req $modelReq --path (Join-Path $venvDir 'Lib\site-packages') | Out-Host
            if ($LASTEXITCODE -eq 0) { $adopted = $true; Write-Ok 'existing environment matches the pins; used as is' }
        }
        if (-not $adopted) {
            if (Test-Path -LiteralPath $venvDir) {
                if (-not (Test-OwnedDir $v5Dir)) { Fail ('The folder ' + $venvDir + ' exists, was not created by this setup, and does not match the pins. Rename or remove it, then run again.') }
                Remove-Item -LiteralPath $venvDir -Recurse -Force
            }
            New-OwnedDir $v5Dir
            Invoke-Native $uvExe @('venv', '--python', $PythonVersion, '--python-preference', 'only-managed', $venvDir)
            $torchOk = $false
            for ($attempt = 1; $attempt -le 2 -and -not $torchOk; $attempt++) {
                & $uvExe @('pip', 'install', '--python', $venvPython, '--no-deps', '--index-url', $TorchIndex, ($torchLine.Trim()))
                if ($LASTEXITCODE -eq 0) { $torchOk = $true } else { Write-Line ('  torch download failed (attempt ' + $attempt + ' of 2); retrying once') }
            }
            if (-not $torchOk) { Fail 'Installing torch failed twice (network). Check the connection, then run START_DEMO_SETUP.bat again; the download resumes from the uv cache.' }
            $restReq = Join-Path $setupDir 'model-requirements-without-torch.txt'
            Get-Content -LiteralPath $modelReq | Where-Object { $_ -notmatch '^torch==' } | Set-Content -LiteralPath $restReq -Encoding ASCII
            Invoke-Native $uvExe @('pip', 'install', '--python', $venvPython, '--no-deps', '-r', $restReq)
            Invoke-Helper @('verify-pins', '--req', $modelReq, '--path', (Join-Path $venvDir 'Lib\site-packages'))
            Write-Ok 'model packages installed and verified'
        }
        Set-Stamp 'venv' $venvStamp
    }

    # 5. App and retrieval packages (installed beside the venv, added to PYTHONPATH by start_demo.ps1)
    Start-Step 'App and retrieval packages (pinned, --no-deps)'
    $appReq = Join-Path $reqDir 'app.txt'
    $appStamp = 'app-' + (Get-Sha256 $appReq)
    if ((Test-Stamp 'app' $appStamp) -and (Test-Path -LiteralPath (Join-Path $appDir 'streamlit'))) {
        Write-Ok 'app packages already installed'
    } else {
        $okExisting = $false
        if (Test-Path -LiteralPath $appDir) {
            & $venvPython $helper verify-pins --req $appReq --path $appDir | Out-Host
            if ($LASTEXITCODE -eq 0) { $okExisting = $true }
        }
        if (-not $okExisting) {
            if (Test-Path -LiteralPath $appRoot) {
                if (-not (Test-OwnedDir $appRoot)) { Fail ('The folder ' + $appRoot + ' exists, was not created by this setup, and does not match the pins. Rename or remove it, then run again.') }
                Remove-Item -LiteralPath $appRoot -Recurse -Force
            }
            New-OwnedDir $appRoot
            Invoke-Native $uvExe @('pip', 'install', '--python', $venvPython, '--no-deps', '--target', $appDir, '-r', $appReq)
        }
        Invoke-Helper @('verify-pins', '--req', $appReq, '--path', $appDir)
        Set-Stamp 'app' $appStamp
        Write-Ok 'app packages installed and verified'
    }
    $retrReq = Join-Path $reqDir 'retrieval.txt'
    $retrStamp = 'retrieval-' + (Get-Sha256 $retrReq)
    if ((Test-Stamp 'retrieval' $retrStamp) -and (Test-Path -LiteralPath (Join-Path $retrDir 'sentence_transformers'))) {
        Write-Ok 'retrieval packages already installed'
    } else {
        $okExisting = $false
        if (Test-Path -LiteralPath $retrDir) {
            & $venvPython $helper verify-pins --req $retrReq --path $retrDir | Out-Host
            if ($LASTEXITCODE -eq 0) { $okExisting = $true }
        }
        if (-not $okExisting) {
            if (Test-Path -LiteralPath $retrDir) {
                if (-not (Test-OwnedDir $retrDir)) { Fail ('The folder ' + $retrDir + ' exists, was not created by this setup, and does not match the pins. Rename or remove it, then run again.') }
                Remove-Item -LiteralPath $retrDir -Recurse -Force
            }
            New-OwnedDir $retrDir
            Invoke-Native $uvExe @('pip', 'install', '--python', $venvPython, '--no-deps', '--target', $retrDir, '-r', $retrReq)
        }
        Invoke-Helper @('verify-pins', '--req', $retrReq, '--path', $retrDir)
        Set-Stamp 'retrieval' $retrStamp
        Write-Ok 'retrieval packages installed and verified'
    }

    # 6. Models
    Start-Step 'Public embedding and cross-encoder models, then the pinned Qwen base model'
    $embedSnap = Join-Path $modelCache ('models--sentence-transformers--all-MiniLM-L6-v2\snapshots\' + $EmbedRevision)
    $crossSnap = Join-Path $modelCache ('models--cross-encoder--ms-marco-MiniLM-L-6-v2\snapshots\' + $CrossRevision)
    $modelStamp = 'models-' + $EmbedRevision + '-' + $CrossRevision
    if (-not ((Test-Stamp 'models' $modelStamp) -and (Test-Path -LiteralPath (Join-Path $embedSnap 'model.safetensors')) -and (Test-Path -LiteralPath (Join-Path $crossSnap 'model.safetensors')))) {
        New-OwnedDir $modelCache
        Invoke-Helper @('models', '--cache', $modelCache)
        Set-Stamp 'models' $modelStamp
    } else { Write-Ok 'embedding and cross-encoder already present' }
    $qwenStamp = 'qwen-' + $Revision
    if (Test-Path -LiteralPath (Join-Path $v8Out 'reshard_manifest.json')) {
        Write-Ok 'Qwen download not needed: the resharded model is present (it is verified in step 7)'
    } elseif ((Test-Stamp 'qwen-download' $qwenStamp) -and (Test-Path -LiteralPath (Join-Path $downloadDir 'model-00002-of-00002.safetensors'))) {
        Write-Ok 'Qwen base already downloaded and verified'
    } else {
        Invoke-QwenDownload
    }

    # 7. Reshard the base model (lossless; keeps loader RAM bounded on Windows)
    Start-Step 'Reshard the pinned base model'
    $resharded = $false
    if (Test-Path -LiteralPath (Join-Path $v8Out 'reshard_manifest.json')) {
        try {
            Invoke-Helper @('verify-derived', '--path', $v8Out)
            $resharded = $true
            Write-Ok 'resharded model already present and verified'
        } catch {
            if (-not (Test-Stamp 'reshard-started' $v8Out)) {
                Fail ('The resharded model in ' + $v8Out + ' failed its check and was not made by this setup. Rename or remove that folder, then run START_DEMO_SETUP.bat again.')
            }
            Write-Line ('  The resharded model made by this setup failed its check and will be rebuilt: ' + $_.Exception.Message)
        }
    }
    if (-not $resharded) {
        if (Test-Path -LiteralPath $v8Out) {
            if (Test-Stamp 'reshard-started' $v8Out) {
                Remove-Item -LiteralPath $v8Out -Recurse -Force   # unfinished or damaged output created by this script
            } else {
                Fail ('The folder ' + $v8Out + ' exists without a finished reshard and was not created by this setup. Rename or remove it, then run again.')
            }
        }
        if (-not (Test-Path -LiteralPath (Join-Path $downloadDir 'model-00002-of-00002.safetensors'))) {
            Invoke-QwenDownload   # step 6 skipped the download because a resharded copy existed
        }
        New-OwnedDir $v8Root
        New-Item -ItemType Directory -Force -Path (Join-Path $v8Root 'sharded') | Out-Null
        Set-Stamp 'reshard-started' $v8Out
        Push-Location $repo
        try {
            Invoke-Native $venvPython @('-m', 'finetune.reshard_v8', '--source', $downloadDir, '--output', $v8Out)
        } finally { Pop-Location }
        Invoke-Helper @('verify-derived', '--path', $v8Out)
        Remove-Item -LiteralPath $downloadDir -Recurse -Force   # this script's own download folder
        Write-Ok 'resharded and verified; download folder removed'
    }

    # 8. Assets, then the final check
    Start-Step 'Unpack and verify the assets (adapter and demo state)'
    $assetStamp = 'assets-' + $expected
    if ((Test-Stamp 'assets' $assetStamp) -and (Test-Path -LiteralPath (Join-Path $stateDir 'data\processed\tenderai.sqlite'))) {
        Write-Ok 'assets already in place'
    } else {
        if (Test-Path -LiteralPath $stagingDir) { Remove-Item -LiteralPath $stagingDir -Recurse -Force }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $stagingDir)
        $manifest = Get-Manifest $stagingDir
        if (-not (Test-TreeMatchesManifest (Join-Path $stagingDir 'adapter') 'adapter' $manifest)) { Fail 'The unpacked adapter does not match manifest.json.' }
        if (-not (Test-TreeMatchesManifest (Join-Path $stagingDir 'state') 'state' $manifest)) { Fail 'The unpacked demo state does not match manifest.json.' }
        $targets = @(
            @{ src = (Join-Path $stagingDir 'adapter'); dst = $adapterDir; prefix = 'adapter'; name = 'adapter' },
            @{ src = (Join-Path $stagingDir 'state'); dst = $stateDir; prefix = 'state'; name = 'state' }
        )
        foreach ($t in $targets) {
            if (Test-Path -LiteralPath $t.dst) {
                if (Test-TreeMatchesManifest $t.dst $t.prefix $manifest) { Write-Ok ($t.name + ' already in place and matches the manifest'); continue }
                if (-not (Test-Stamp ('dest-' + $t.name) $t.dst)) {
                    Fail ('The folder ' + $t.dst + ' exists and does not match the assets. It was not created by this setup; rename or remove it, then run again.')
                }
                Remove-Item -LiteralPath $t.dst -Recurse -Force
            }
            Set-Stamp ('dest-' + $t.name) $t.dst   # recorded first so an interrupted copy is redone on rerun
            New-Item -ItemType Directory -Force -Path $t.dst | Out-Null
            Copy-Item -Path (Join-Path $t.src '*') -Destination $t.dst -Recurse -Force
            if (-not (Test-TreeMatchesManifest $t.dst $t.prefix $manifest)) { Fail ('Copied ' + $t.name + ' does not match manifest.json.') }
            Write-Ok ($t.name + ' copied to ' + $t.dst + ' and verified against manifest.json')
        }
        Remove-Item -LiteralPath $stagingDir -Recurse -Force
        Set-Stamp 'assets' $assetStamp
    }

    Write-Line '  Final check (Python imports and CUDA):'
    Set-DemoEnvironment
    $savedPath = $env:PYTHONPATH
    try {
        $check = @'
import torch, streamlit, chromadb, transformers, peft, bitsandbytes, xgrammar, sentence_transformers
print('cuda_available=' + str(torch.cuda.is_available()))
print('torch=' + torch.__version__)
'@
        $checkFile = Join-Path $setupDir 'final_check.py'
        Set-Content -LiteralPath $checkFile -Value $check -Encoding ASCII
        $out = & $venvPython $checkFile
        if ($LASTEXITCODE -ne 0) { Fail ('An import failed in the final check: ' + ($out -join ' ')) }
        $out | ForEach-Object { Write-Line ('  ' + $_) }
        if (($out -join ' ') -notmatch 'cuda_available=True') {
            Write-Line '  WARNING: CUDA is not available to PyTorch. The GPU demo will not start; the CPU backup (-Cpu) still works.'
        } else { Write-Ok 'CUDA is available to PyTorch' }
    } finally {
        $env:PYTHONPATH = $savedPath
    }
    Write-Line ''
    Write-Line 'Setup finished. To start the demo, double-click START_DEMO.bat in the repository, or run:'
    Write-Line ('  powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $repo 'scripts\start_demo.ps1') + '"')
    Write-Line 'Then open http://127.0.0.1:8501 and stop the demo with Ctrl+C.'
    exit 0
} catch {
    Write-Line ''
    Write-Line ('FAILED: ' + $_.Exception.Message)
    Write-Line ('Next: fix the problem described above (details in ' + $logPath + '; troubleshooting table in docs\TEAMMATE_SETUP.md), then run START_DEMO_SETUP.bat again. Finished steps are skipped.')
    exit 1
} finally {
    if ($transcript) { try { Stop-Transcript | Out-Null } catch { } }
}
