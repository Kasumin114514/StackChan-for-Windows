<#
.SYNOPSIS
Build the CoreS3 firmware derived from xangi-stackchan in the local PlatformIO environment.
.PARAMETER Upload
Write the firmware to the connected device after a successful build.
.PARAMETER Port
Serial port used for an explicitly requested upload.
.EXAMPLE
.\Build-Firmware.ps1
.NOTES
See firmware/README.md for dependencies and the terms covering the built-in audio.
#>
[CmdletBinding(DefaultParameterSetName = 'Build')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Upload')] [switch] $Upload,
    [Parameter(Mandatory, ParameterSetName = 'Upload')] [ValidatePattern('^COM[1-9][0-9]*$')] [string] $Port
)

$ErrorActionPreference = 'Stop'
$localPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $localPython)) { throw 'Run .\Setup.ps1 first.' }
$buildRoot = $PSScriptRoot
$drive = $null
$subst = Join-Path $env:SystemRoot 'System32\subst.exe'
$saved = @{}
try {
    # Some Espressif SDK members exceed MAX_PATH under the physical OneDrive path.
    if ($buildRoot.Length -gt 32 -or $buildRoot -match '[^!-~]') {
        $used = [IO.DriveInfo]::GetDrives().Name
        foreach ($letter in 'STUVWXYZRQPONMLKJIHGFED'.ToCharArray()) {
            $candidate = $letter.ToString() + ':'
            if ($used -contains ($candidate + '\')) { continue }
            $reason = & $subst $candidate $PSScriptRoot 2>&1
            if ($LASTEXITCODE -eq 0) {
                $drive = $candidate
                $buildRoot = $drive + '\'
                break
            }
        }
        if (!$drive) { throw "Could not create a temporary short drive for the ESP32 SDK. $reason" }
    }
    $venv = [IO.Path]::Combine($buildRoot, '.venv')
    $python = [IO.Path]::Combine($venv, 'Scripts\python.exe')
    $core = [IO.Path]::Combine($buildRoot, '.platformio')
    $environment = @{
        PLATFORMIO_CORE_DIR = $core
        PLATFORMIO_SETTING_ENABLE_TELEMETRY = 'No'
        PIP_CACHE_DIR = [IO.Path]::Combine($core, '.cache\pip')
        VIRTUAL_ENV = $venv
        PYTHONEXEPATH = $python
        PYTHONUTF8 = '1'
        PATH = "$venv\Scripts;$env:PATH"
    }
    foreach ($name in $environment.Keys) {
        $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
    }
    $project = [IO.Path]::Combine($buildRoot, 'firmware')
    $pioArgs = @('run', '--project-dir', $project, '-e', 'cores3-main', '-j', '4')
    if ($Upload) { $pioArgs += @('-t', 'upload', '--upload-port', $Port) }
    & $python -I -m platformio @pioArgs
    if ($LASTEXITCODE -ne 0) { throw "PlatformIO failed ($LASTEXITCODE)." }
} finally {
    foreach ($name in $saved.Keys) {
        if ($null -eq $saved[$name]) {
            Remove-Item -LiteralPath "Env:\$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
        }
    }
    if ($drive -and [IO.Directory]::Exists($buildRoot)) {
        & $localPython -I -c 'import os, sys; sys.exit(0 if os.path.samefile(sys.argv[1], sys.argv[2]) else 1)' $buildRoot $PSScriptRoot
        if ($LASTEXITCODE -eq 0) { & $subst $drive /D | Out-Null }
    }
}
