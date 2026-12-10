function Test-InstallerPython {
    param(
        [string]$ExePath,
        [string[]]$Prefix = @()
    )

    if (-not $ExePath -or -not (Test-Path -LiteralPath $ExePath -PathType Leaf)) {
        return $false
    }
    $probe = 'import sys; sys.exit(1) if sys.version_info < (3, 11) or sys.version_info >= (3, 15) else print(''agsci-python-ok'')'
    try {
        $result = if ($Prefix -and $Prefix.Count -gt 0) {
            & $ExePath @Prefix -I -c $probe 2>$null
        } else {
            & $ExePath -I -c $probe 2>$null
        }
    } catch {
        # Windows PowerShell can turn a failed native probe's stderr into an exception.
        return $false
    }
    return ($LASTEXITCODE -eq 0 -and $result -is [string] -and $result -ceq 'agsci-python-ok')
}

function Find-InstallerPython {
    # 1. Explicit py.exe launcher versions first so Python 3.15+ defaults don't hide 3.11-3.14.
    foreach ($pyCmd in (Get-Command 'py.exe' -CommandType Application -All -ErrorAction SilentlyContinue)) {
        foreach ($verFlag in @('-3.14', '-3.13', '-3.12', '-3.11', '-3')) {
            if (Test-InstallerPython -ExePath $pyCmd.Path -Prefix @($verFlag)) {
                return @{ Path = $pyCmd.Path; Prefix = @($verFlag) }
            }
        }
    }

    # 2. python.exe / python3.exe on PATH.
    foreach ($name in @('python.exe', 'python3.exe')) {
        foreach ($command in (Get-Command $name -CommandType Application -All -ErrorAction SilentlyContinue)) {
            if (Test-InstallerPython -ExePath $command.Path) {
                return @{ Path = $command.Path; Prefix = @() }
            }
        }
    }

    # 3. Previously bootstrapped portable Python and standard non-PATH install directories.
    $candidates = New-Object System.Collections.Generic.List[string]
    if ($env:LOCALAPPDATA) {
        $candidates.Add((Join-Path $env:LOCALAPPDATA 'agent-scientist\python-bootstrap\python\python.exe'))
        foreach ($tag in @('Python314', 'Python313', 'Python312', 'Python311')) {
            $candidates.Add((Join-Path $env:LOCALAPPDATA "Programs\Python\$tag\python.exe"))
        }
    }
    foreach ($baseDir in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, 'C:\Program Files')) {
        if (-not $baseDir) { continue }
        foreach ($tag in @('Python314', 'Python313', 'Python312', 'Python311')) {
            $candidates.Add((Join-Path $baseDir "$tag\python.exe"))
        }
    }

    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (Test-InstallerPython -ExePath $candidate) {
            return @{ Path = $candidate; Prefix = @() }
        }
    }
    return $null
}

function Get-WindowsArch {
    try {
        $arch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
        if ($arch -eq 'Arm64') { return 'win32-arm64' }
        if ($arch -eq 'X64') { return 'win32-x64' }
    } catch {
        # Older .NET runtimes fall back to environment variables below.
    }
    $envArch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    if ($envArch -and $envArch.ToUpperInvariant() -eq 'ARM64') { return 'win32-arm64' }
    return 'win32-x64'
}

function Install-PortablePython {
    if (-not $env:LOCALAPPDATA) {
        throw 'LOCALAPPDATA is not set.'
    }

    $artifacts = @{
        'win32-x64' = @{
            Url = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261021/cpython-3.14.9+20261021-x86_64-pc-windows-msvc-install_only.tar.gz'
            Sha256 = '60739023ce2d9dee1dfde665c73bc61735cd8ecc5e0277345f1dc0ba6c0fc9ba'
        }
        'win32-arm64' = @{
            Url = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261021/cpython-3.14.9+20261021-aarch64-pc-windows-msvc-install_only.tar.gz'
            Sha256 = 'b7af5a4655fcf919f00ef9426f9737637de73062bf9953cc0c13e50e516f282a'
        }
    }

    $archKey = Get-WindowsArch
    $artifact = $artifacts[$archKey]
    $baseRoot = Join-Path $env:LOCALAPPDATA 'agent-scientist'
    $bootstrapDir = Join-Path $baseRoot 'python-bootstrap'
    $bootstrapExe = Join-Path $bootstrapDir 'python\python.exe'
    if (Test-InstallerPython -ExePath $bootstrapExe) {
        return $bootstrapExe
    }

    Write-Host 'No Python 3.11-3.14 found; downloading portable Python 3.14.9 into AppData\Local\agent-scientist...' -ForegroundColor Cyan

    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    New-Item -ItemType Directory -Path $baseRoot -Force | Out-Null

    $tempDir = Join-Path $baseRoot ("tmp-python-" + [Guid]::NewGuid().ToString('N'))
    $archive = Join-Path $tempDir 'python-standalone.tar.gz'
    $stageDir = Join-Path $tempDir 'stage'
    New-Item -ItemType Directory -Path $stageDir -Force | Out-Null

    try {
        Invoke-WebRequest -UseBasicParsing -Uri $artifact.Url -OutFile $archive
        $actualHash = (Get-FileHash -Algorithm SHA256 -Path $archive).Hash.ToLowerInvariant()
        if ($actualHash -ne $artifact.Sha256) {
            throw "Downloaded Python checksum mismatch (expected $($artifact.Sha256), got $actualHash)."
        }

        $tarCmd = Get-Command 'tar.exe' -CommandType Application -ErrorAction SilentlyContinue
        if (-not $tarCmd) {
            throw 'Built-in tar.exe was not found to extract portable Python.'
        }
        & $tarCmd.Path -xzf $archive -C $stageDir
        if ($LASTEXITCODE -ne 0) {
            throw "tar.exe extraction failed with exit code $LASTEXITCODE."
        }

        $stagedExe = Join-Path $stageDir 'python\python.exe'
        if (-not (Test-InstallerPython -ExePath $stagedExe)) {
            throw 'Extracted portable Python failed the 3.11-3.14 health check.'
        }

        if (Test-Path -LiteralPath $bootstrapDir) {
            Remove-Item -LiteralPath $bootstrapDir -Recurse -Force
        }
        Move-Item -LiteralPath (Join-Path $stageDir 'python') -Destination (New-Item -ItemType Directory -Path $bootstrapDir -Force).FullName
        return $bootstrapExe
    } finally {
        if (Test-Path -LiteralPath $tempDir) {
            Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Invoke-InstallerPython {
    param([string]$Script, [string[]]$Arguments)

    $found = Find-InstallerPython
    if ($found) {
        $prefix = $found.Prefix
        if ($prefix -and $prefix.Count -gt 0) {
            & $found.Path @prefix $Script @Arguments
        } else {
            & $found.Path $Script @Arguments
        }
        return
    }

    $bootstrapError = $null
    try {
        $portableExe = Install-PortablePython
        if (Test-InstallerPython -ExePath $portableExe) {
            & $portableExe $Script @Arguments
            return
        }
    } catch {
        $bootstrapError = $_.Exception.Message
    }

    Write-Host ''
    Write-Host 'No working Python 3.11 to 3.14 was found (3.15+ is not supported by the pinned runtime yet).' -ForegroundColor Red
    if ($bootstrapError) {
        Write-Host "Automatic portable Python download failed: $bootstrapError" -ForegroundColor Yellow
    }
    Write-Host ''
    Write-Host 'Install Python cleanly using one of these options, then re-run the installer:'
    Write-Host '  Option 1 (fastest): winget install --id Python.Python.3.13 -e --source winget' -ForegroundColor Cyan
    Write-Host '  Option 2:           Install Python 3.11-3.14 from https://www.python.org/downloads/ with "Add python.exe to PATH" checked.'
    Write-Host '  Note:               If Windows opens the Microsoft Store shortcut, disable the python.exe alias under:'
    Write-Host '                      Settings > Apps > Advanced app settings > App execution aliases'
    Write-Host ''
    exit 1
}
