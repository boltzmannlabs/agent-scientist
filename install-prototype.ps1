$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'distribution\scripts\windows_python.ps1')
$script = Join-Path $PSScriptRoot 'distribution\scripts\install.py'
Invoke-InstallerPython -Script $script -Arguments $args
exit $LASTEXITCODE
