$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'install-sci.ps1') @args
exit $LASTEXITCODE
