$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'distribution\scripts\install.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $script @args
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $script @args
} else {
    throw 'Python 3.11 or newer is required. Install Python, reopen PowerShell and retry.'
}
exit $LASTEXITCODE
