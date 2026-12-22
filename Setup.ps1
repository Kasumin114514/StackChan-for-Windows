<#
.SYNOPSIS
Prepare the offline development environment using local Python and wheels.
.DESCRIPTION
Expects tools\python and tools\wheels from an offline distribution. For a source
checkout, use the virtual environment and requirements-ui.txt described in README.md.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$base = Join-Path $PSScriptRoot 'tools\python'
$venv = Join-Path $PSScriptRoot '.venv'
$python = Join-Path $venv 'Scripts\python.exe'
$config = Join-Path $venv 'pyvenv.cfg'
$oldHome = $null
if (Test-Path -LiteralPath $config) {
    $homeLine = Get-Content -LiteralPath $config -Encoding utf8 | Where-Object { $_ -match '^home\s*=' } | Select-Object -First 1
    if ($homeLine) { $oldHome = ($homeLine -split '=', 2)[1].Trim() }
}
$relocated = $oldHome -and $oldHome -ne $base
if ($oldHome -ne $base -or !(Test-Path -LiteralPath $python)) {
    & (Join-Path $base 'python.exe') -I -m venv --copies --prompt StackChan $venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the StackChan virtual environment.' }
}
$site = Join-Path $venv 'Lib\site-packages'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'tools\stackchan_environment.py') -Destination $site
[IO.File]::WriteAllText((Join-Path $site 'stackchan_environment.pth'), "import stackchan_environment`n", [Text.Encoding]::ASCII)
$install = @('--isolated', '--disable-pip-version-check', '--no-cache-dir', 'install',
    '--no-index', '--find-links', (Join-Path $PSScriptRoot 'tools\wheels'),
    '--require-hashes', '-r', (Join-Path $PSScriptRoot 'requirements.lock'))
# Windows console launchers contain the absolute interpreter path.
if ($relocated) { $install += '--force-reinstall' }
& $python -I -m pip @install
if ($LASTEXITCODE -ne 0) { throw 'Offline installation failed.' }
& $python -I -m pip check
if ($LASTEXITCODE -ne 0) { throw 'A dependency is missing or incompatible.' }
