<#
.SYNOPSIS
Open a PowerShell session with the project virtual environment active.
.EXAMPLE
.\Open-StackChan.ps1
.NOTES
To start the desktop UI inside this shell, run python tools\stackchan_app.py.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$activate = Join-Path $PSScriptRoot '.venv\Scripts\Activate.ps1'
if (!(Test-Path -LiteralPath $activate)) { throw 'Run .\Setup.ps1 first.' }
$shellName = if ($PSEdition -eq 'Core') { 'pwsh.exe' } else { 'powershell.exe' }
$oldCore = $env:PLATFORMIO_CORE_DIR
$oldCache = $env:PIP_CACHE_DIR
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PLATFORMIO_CORE_DIR = Join-Path $PSScriptRoot '.platformio'
    $env:PIP_CACHE_DIR = Join-Path $env:PLATFORMIO_CORE_DIR '.cache\pip'
    & (Join-Path $PSHOME $shellName) -NoLogo -NoProfile -NoExit -Command '. .\.venv\Scripts\Activate.ps1 -Prompt StackChan'
} finally {
    $env:PLATFORMIO_CORE_DIR = $oldCore
    $env:PIP_CACHE_DIR = $oldCache
    Pop-Location
}
