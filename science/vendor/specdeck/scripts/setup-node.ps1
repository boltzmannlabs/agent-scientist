# Cold bootstrap only. Warm launches use the saved path without PowerShell startup.
$ErrorActionPreference = 'Stop'
try {
    if ($env:SPECDECK_NODE_OFFLINE -eq '1' -or $env:SPECDECK_SCIENCE_OFFLINE -eq '1') {
        throw 'SpecDeck needs Node 22+. Automatic Node setup is disabled in offline mode.'
    }
    $homePath = $env:SPECDECK_NODE_HOME
    if (-not $homePath) { $homePath = Join-Path $env:LOCALAPPDATA 'SpecDeck2\node' }
    if (-not [IO.Path]::IsPathRooted($homePath)) { throw 'SpecDeck Node directory must be absolute.' }
    $arch = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    switch ($arch) {
        'AMD64' { $platform = 'win-x64' }
        'ARM64' { $platform = 'win-arm64' }
        default { throw 'Automatic SpecDeck Node setup supports Windows x64 and arm64.' }
    }
    $release = Get-Content -LiteralPath (Join-Path $PSScriptRoot '..\runtime\node-releases.txt') | ForEach-Object {
        $fields = $_ -split '\s+'
        if ($fields.Length -eq 4 -and $fields[1] -eq $platform) { ,$fields }
    }
    if (-not $release -or $release[3] -ne 'zip') { throw 'Missing pinned Node release.' }
    $version = $release[0]; $checksum = $release[2]
    [IO.Directory]::CreateDirectory($homePath) | Out-Null
    $stage = Join-Path $homePath ('.download-' + [guid]::NewGuid().ToString())
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    try {
        $archive = "node-v$version-$platform"
        $zip = Join-Path $stage 'node.zip'
        [Console]::Error.WriteLine("SpecDeck: preparing private Node $version ($platform)...")
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri "https://nodejs.org/dist/v$version/$archive.zip" -OutFile $zip -TimeoutSec 300
        if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $checksum) {
            throw 'SpecDeck Node checksum mismatch; nothing installed.'
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $stage
        $runtime = Join-Path $stage 'runtime'
        [IO.Directory]::CreateDirectory($runtime) | Out-Null
        Copy-Item -LiteralPath (Join-Path $stage "$archive\node.exe") -Destination $runtime
        Copy-Item -LiteralPath (Join-Path $stage "$archive\LICENSE") -Destination $runtime
        $destination = Join-Path $homePath $archive
        try { [IO.Directory]::Move($runtime, $destination) }
        catch { if (-not (Test-Path -LiteralPath (Join-Path $destination 'node.exe'))) { throw } }
        # Only execute after verification and atomic publication (Windows locks executables).
        & (Join-Path $destination 'node.exe') (Join-Path $PSScriptRoot 'node-selection.mjs') $homePath
        if ($LASTEXITCODE -ne 0) { throw 'Private Node failed verification.' }
    } finally { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
} catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }
