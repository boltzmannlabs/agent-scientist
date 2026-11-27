$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'distribution\scripts\install_agsci.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $script @args
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $script @args
} else {
    throw 'Install Python 3.11 or newer, then reopen PowerShell.'
}
$status = $LASTEXITCODE
if ($status -ne 0 -or $args -contains '--plan') {
    exit $status
}

$launcherDir = Join-Path $HOME '.agentsci\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $launcherDir) {
    $newPath = if ($userPath) { "$launcherDir;$userPath" } else { $launcherDir }
    [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
}
if (($env:Path -split ';') -notcontains $launcherDir) {
    $env:Path = "$launcherDir;$env:Path"
}
Write-Host ("Start with agsci in a fresh PowerShell, or run & '" + (Join-Path $launcherDir 'agsci.cmd') + "' now.")
