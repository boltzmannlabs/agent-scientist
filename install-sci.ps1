$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'distribution\scripts\windows_python.ps1')
$script = Join-Path $PSScriptRoot 'distribution\scripts\install_sci.py'
Invoke-InstallerPython -Script $script -Arguments $args
$status = $LASTEXITCODE
if ($status -ne 0 -or $args -contains '--plan') {
    exit $status
}

$launcherDir = Join-Path $HOME '.sci\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $launcherDir) {
    $newPath = if ($userPath) { "$launcherDir;$userPath" } else { $launcherDir }
    [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
}
if (($env:Path -split ';') -notcontains $launcherDir) {
    $env:Path = "$launcherDir;$env:Path"
}
Write-Host ("Start with sci in a fresh PowerShell, or run & '" + (Join-Path $launcherDir 'sci.cmd') + "' now.")
