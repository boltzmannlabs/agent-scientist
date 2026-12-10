$ErrorActionPreference = 'Stop'
# Build output contains UTF-8 marks; keep the console from garbling them.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
. (Join-Path $PSScriptRoot 'distribution\scripts\windows_python.ps1')
$script = Join-Path $PSScriptRoot 'distribution\scripts\install_sci.py'
Invoke-InstallerPython -Script $script -Arguments $args
$status = $LASTEXITCODE
if ($status -ne 0 -or $args -contains '--plan') {
    exit $status
}

# Retire legacy %LOCALAPPDATA%\sci\bin shims so `sci` does not hit stale sci.exe wrappers.
if ($env:LOCALAPPDATA) {
    $legacyBin = Join-Path $env:LOCALAPPDATA 'sci\bin'
    $legacyMigrated = Join-Path $env:LOCALAPPDATA 'sci\bin.legacy-migrated'
    if (Test-Path -LiteralPath $legacyBin -PathType Container) {
        try {
            $legacyShims = Get-ChildItem -LiteralPath $legacyBin -File -ErrorAction SilentlyContinue | Where-Object {
                $_.Name -match '^(sci|agent-sci|agent-scientist|agsci|sci-acp|sci-agent)([_-].*|\.(exe|cmd|bat|ps1)|\.exe__main\.py)?$'
            }
            if ($legacyShims) {
                New-Item -ItemType Directory -Path $legacyMigrated -Force | Out-Null
                foreach ($item in $legacyShims) {
                    $dest = Join-Path $legacyMigrated $item.Name
                    Move-Item -LiteralPath $item.FullName -Destination $dest -Force -ErrorAction SilentlyContinue
                }
            }
        } catch {
            # Non-fatal cleanup; PATH ordering below also prioritizes $HOME\.sci\bin.
        }
    }
}

# Ensure $HOME\.sci and any bootstrapped portable Python stay readable/executable by the current user
# even if installed from an elevated PowerShell.
$aclTargets = @((Join-Path $HOME '.sci'))
if ($env:LOCALAPPDATA) {
    $bootstrapPy = Join-Path $env:LOCALAPPDATA 'agent-scientist\python-bootstrap'
    if (Test-Path -LiteralPath $bootstrapPy -PathType Container) {
        $aclTargets += $bootstrapPy
    }
}
$icaclsCmd = Get-Command 'icacls.exe' -CommandType Application -ErrorAction SilentlyContinue
if ($icaclsCmd) {
    $grantTarget = $null
    try {
        $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        if ($sid) { $grantTarget = "*${sid}:(OI)(CI)F" }
    } catch { }
    if (-not $grantTarget -and $env:USERNAME) {
        $grantTarget = if ($env:USERDOMAIN) { "$env:USERDOMAIN\${env:USERNAME}:(OI)(CI)F" } else { "${env:USERNAME}:(OI)(CI)F" }
    }
    if ($grantTarget) {
        foreach ($target in $aclTargets) {
            if (Test-Path -LiteralPath $target -PathType Container) {
                try { & $icaclsCmd.Path $target /grant $grantTarget /T /C /Q 2>$null | Out-Null } catch { }
            }
        }
    }
}

$launcherDir = Join-Path $HOME '.sci\bin'
$legacyBinNorm = if ($env:LOCALAPPDATA) { (Join-Path $env:LOCALAPPDATA 'sci\bin').TrimEnd('\').ToLowerInvariant() } else { '' }
$launcherNorm = $launcherDir.TrimEnd('\').ToLowerInvariant()

function Update-SciPathList([string]$RawPath) {
    $parts = @()
    $seen = New-Object 'System.Collections.Generic.HashSet[string]'
    $seen.Add($launcherNorm) | Out-Null
    $parts += $launcherDir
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
[Environment]::SetEnvironmentVariable('Path', (Update-SciPathList $userPath), 'User')
$env:Path = Update-SciPathList $env:Path
Write-Host ("Start with sci in a fresh PowerShell, or run & '" + (Join-Path $launcherDir 'sci.cmd') + "' now.")
