function Invoke-InstallerPython {
    param([string]$Script, [string[]]$Arguments)

    $probe = 'import sys; sys.exit(1) if sys.version_info < (3, 11) or sys.version_info >= (3, 15) else print(''agsci-python-ok'')'
    foreach ($name in @('py.exe', 'python.exe', 'python3.exe')) {
        $prefix = @()
        if ($name -eq 'py.exe') {
            $prefix = @('-3')
        }
        foreach ($command in (Get-Command $name -CommandType Application -All -ErrorAction SilentlyContinue)) {
            try {
                $result = & $command.Path @prefix -I -c $probe 2>$null
            } catch {
                # Windows PowerShell can turn a failed native probe's stderr into an exception.
                continue
            }
            if ($LASTEXITCODE -eq 0 -and $result -is [string] -and $result -ceq 'agsci-python-ok') {
                & $command.Path @prefix $Script @Arguments
                return
            }
        }
    }
    throw 'No working Python 3.11 to 3.14 was found (3.15 and newer are not supported by the pinned runtime yet). Install Python from python.org with the Add python.exe to PATH option, then reopen PowerShell. If Windows finds only the Microsoft Store shortcut, check Settings > Apps > Advanced app settings > App execution aliases.'
}
