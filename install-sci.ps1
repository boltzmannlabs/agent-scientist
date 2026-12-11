$ErrorActionPreference = 'Stop'
# Build output contains UTF-8 marks; keep the console from garbling them.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$allowElevated = ($env:SCI_ALLOW_ELEVATED -eq '1')
$forwardArgs = @()
foreach ($arg in $args) {
    if ($arg -ieq '-AllowElevated' -or $arg -ieq '--allow-elevated') {
        $allowElevated = $true
    } else {
        $forwardArgs += $arg
    }
}
$isPlan = ($forwardArgs -contains '--plan')

# Normalize 8.3 short paths (e.g. FIRST~1.LAS) so path comparisons stay consistent.
foreach ($envName in @('USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'TEMP', 'TMP')) {
    $raw = [Environment]::GetEnvironmentVariable($envName, 'Process')
    if ($raw -and $raw.Contains('~') -and (Test-Path -LiteralPath $raw)) {
        try {
            $long = (Get-Item -LiteralPath $raw -Force).FullName
            if ($long) {
                [Environment]::SetEnvironmentVariable($envName, $long, 'Process')
            }
        } catch { }
    }
}

$winRoot = if ($env:SystemRoot) { $env:SystemRoot.TrimEnd('\').ToLowerInvariant() } else { 'c:\windows' }
$scriptNorm = ([System.IO.Path]::GetFullPath($PSScriptRoot)).TrimEnd('\').ToLowerInvariant()
$cwdNorm = ([System.IO.Path]::GetFullPath((Get-Location).Path)).TrimEnd('\').ToLowerInvariant()
if (-not $isPlan -and (
    $scriptNorm -eq $winRoot -or $scriptNorm.StartsWith($winRoot + '\') -or
    $cwdNorm -eq $winRoot -or $cwdNorm.StartsWith($winRoot + '\')
)) {
    Write-Host "Do not run or clone Agent Scientist inside $env:SystemRoot (for example System32)."
    Write-Host "Clone into your user folder instead, e.g. $HOME\sci-hermes-lab\distribution, and run .\install-sci.ps1 from there."
    exit 1
}

$isElevated = $false
try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    $isElevated = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
} catch { }
if ($isElevated -and -not $allowElevated -and -not $isPlan) {
    Write-Host 'Please run install-sci.ps1 from a normal (non-Administrator) PowerShell window so ~/.sci is owned by your user account.'
    Write-Host 'Pass -AllowElevated only if running elevated intentionally.'
    exit 1
}

. (Join-Path $PSScriptRoot 'distribution\scripts\windows_python.ps1')
$script = Join-Path $PSScriptRoot 'distribution\scripts\install_sci.py'
$env:SCI_INSTALLER_MANAGES_PATH = '1'
try {
    Invoke-InstallerPython -Script $script -Arguments $forwardArgs
    $status = $LASTEXITCODE
} finally {
    Remove-Item Env:SCI_INSTALLER_MANAGES_PATH -ErrorAction SilentlyContinue
}
if ($status -ne 0 -or $isPlan) {
    exit $status
}

# Retire legacy shims (.exe/.bat/.ps1, plus stale .cmd in legacy dirs) so Windows PATHEXT
# never picks an old sci.exe over $HOME\.sci\bin\sci.cmd.
function Move-LegacyShims([string]$BinDir, [string]$MigratedDir, [bool]$IncludeCmd) {
    if (-not $BinDir -or -not (Test-Path -LiteralPath $BinDir -PathType Container)) {
        return
    }
    $extPattern = if ($IncludeCmd) { '(\.(exe|cmd|bat|ps1)|\.exe__main\.py)?' } else { '(\.(exe|bat|ps1)|\.exe__main\.py)' }
    $regex = '^(sci|agent-sci|agent-scientist|agsci|sci-acp|sci-agent)(_-.*|' + $extPattern + ')$'
    try {
        $items = Get-ChildItem -LiteralPath $BinDir -File -ErrorAction SilentlyContinue | Where-Object {
            $_.Name -match $regex
        }
        if ($items) {
            New-Item -ItemType Directory -Path $MigratedDir -Force | Out-Null
            foreach ($item in $items) {
                $dest = Join-Path $MigratedDir $item.Name
                Move-Item -LiteralPath $item.FullName -Destination $dest -Force -ErrorAction SilentlyContinue
            }
        }
    } catch { }
}

if ($env:LOCALAPPDATA) {
    Move-LegacyShims (Join-Path $env:LOCALAPPDATA 'sci\bin') (Join-Path $env:LOCALAPPDATA 'sci\bin.legacy-migrated') $true
}
Move-LegacyShims (Join-Path $HOME '.local\bin') (Join-Path $HOME '.local\bin.legacy-migrated') $true
Move-LegacyShims (Join-Path $HOME '.sci\bin') (Join-Path $HOME '.sci\bin.legacy-migrated') $false

$launcherDir = Join-Path $HOME '.sci\bin'
$legacyBinNorm = if ($env:LOCALAPPDATA) { (Join-Path $env:LOCALAPPDATA 'sci\bin').TrimEnd('\').ToLowerInvariant() } else { '' }
$launcherNorm = $launcherDir.TrimEnd('\').ToLowerInvariant()

function Update-SciPathList([string]$RawPath, [bool]$PrependManaged) {
    $parts = @()
    $seen = New-Object 'System.Collections.Generic.HashSet[string]'
    if ($PrependManaged) {
        $seen.Add($launcherNorm) | Out-Null
        $parts += $launcherDir
    }
    if ($RawPath) {
        foreach ($entry in ($RawPath -split ';')) {
            $trimmed = $entry.Trim()
            if (-not $trimmed) { continue }
            $norm = $trimmed.TrimEnd('\').ToLowerInvariant()
            if ($legacyBinNorm -and $norm -eq $legacyBinNorm) { continue }
            if ($seen.Add($norm)) {
                $parts += $trimmed
            }
        }
    }
    return ($parts -join ';')
}

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::SetEnvironmentVariable('Path', (Update-SciPathList $userPath $true), 'User')
if ($isElevated -and $legacyBinNorm) {
    try {
        $machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        if ($machinePath) {
            $cleanedMachine = Update-SciPathList $machinePath $false
            if ($cleanedMachine -ne $machinePath) {
                [Environment]::SetEnvironmentVariable('Path', $cleanedMachine, 'Machine')
            }
        }
    } catch { }
}
$env:Path = Update-SciPathList $env:Path $true

$expectedCmd = (Join-Path $launcherDir 'sci.cmd').ToLowerInvariant()
try {
    $resolved = @(Get-Command sci -All -ErrorAction SilentlyContinue)
    if ($resolved.Count -gt 0 -and $resolved[0].Source.ToLowerInvariant() -ne $expectedCmd) {
        Write-Warning ("Another 'sci' executable shadows Agent Scientist on PATH: " + $resolved[0].Source + ". Remove or move it aside so " + (Join-Path $launcherDir 'sci.cmd') + " runs.")
    }
} catch { }

Write-Host ("Start with sci in a fresh PowerShell, or run & '" + (Join-Path $launcherDir 'sci.cmd') + "' now.")
