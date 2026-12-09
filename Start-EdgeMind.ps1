param([switch]$Check, [switch]$Probe)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path -LiteralPath 'selfhost.json')) {
    Copy-Item -LiteralPath 'selfhost.example.json' -Destination 'selfhost.json'
}
$runArgs = @('-X', 'utf8', 'run.py')
if ($Check) { $runArgs += '--check' }
if ($Probe) { $runArgs += '--probe' }
& python @runArgs
exit $LASTEXITCODE
