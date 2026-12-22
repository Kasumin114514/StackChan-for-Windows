<#
.SYNOPSIS
Build the Windows launcher, camera and speech worker, and Strider viewer.
.PARAMETER OpenCvRoot
Path to an OpenCV 4.5.5 Windows build with headers and x64 import libraries.
.EXAMPLE
.\Build.ps1 -OpenCvRoot C:\opencv\build
.NOTES
Keep the OpenCV and Strider notices with redistributed builds. See THIRD_PARTY_NOTICES.md.
#>
[CmdletBinding()]
param(
    [string] $OpenCvRoot = (Join-Path $PSScriptRoot 'deps\opencv')
)

$ErrorActionPreference = 'Stop'
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Install the Visual Studio Desktop development with C++ workload.' }
$vc = Get-ChildItem -Directory -LiteralPath (Join-Path $vs 'VC\Tools\MSVC') |
    Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'bin\Hostx64\x64\cl.exe') } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
$kits = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
$sdk = Get-ChildItem -Directory -LiteralPath (Join-Path $kits 'Include') |
    Where-Object { (Test-Path -LiteralPath (Join-Path $_.FullName 'ucrt\stdio.h')) -and
                   (Test-Path -LiteralPath (Join-Path $_.FullName 'cppwinrt\winrt\Windows.Media.SpeechSynthesis.h')) -and
                   (Test-Path -LiteralPath (Join-Path $kits "Lib\$($_.Name)\um\x64\WindowsApp.lib")) } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (!$vc -or !$sdk) { throw 'MSVC x64 or the Windows SDK is missing.' }
$libPath = Join-Path $OpenCvRoot 'lib\opencv_world455.lib'
if (!(Test-Path -LiteralPath $libPath)) { $libPath = Join-Path $OpenCvRoot 'x64\vc15\lib\opencv_world455.lib' }
$opencvLibrary = (Resolve-Path -LiteralPath $libPath).Path
$openCvInclude = (Resolve-Path -LiteralPath (Join-Path $OpenCvRoot 'include')).Path
$toolsDir = Join-Path $vc.FullName 'bin\Hostx64\x64'
$sdkLib = Join-Path $kits "Lib\$($sdk.Name)"
$tempDir = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))))
$oldPath = $env:Path
Push-Location -LiteralPath $tempDir.FullName
try {
    $env:Path = "$toolsDir;$oldPath"
    $compilerArgs = @('/nologo', '/O2', '/MD', '/EHsc', '/std:c++17', '/W3',
        "/I$openCvInclude", "/I$($vc.FullName)\include",
        "/I$($sdk.FullName)\ucrt", "/I$($sdk.FullName)\shared", "/I$($sdk.FullName)\um", "/I$($sdk.FullName)\cppwinrt",
        '/FeStackChanWorker.exe', (Join-Path $PSScriptRoot 'StackChanWorker.cpp'), '/link',
        "/LIBPATH:$($vc.FullName)\lib\x64", "/LIBPATH:$sdkLib\ucrt\x64", "/LIBPATH:$sdkLib\um\x64", $opencvLibrary, 'shell32.lib', 'windowsapp.lib')
    & (Join-Path $toolsDir 'cl.exe') @compilerArgs
    if ($LASTEXITCODE -ne 0) { throw "C++ build failed ($LASTEXITCODE)." }
    $launcherArgs = @('/nologo', '/O2', '/MT', '/EHsc', '/std:c++17', '/W3', '/utf-8',
        "/I$($vc.FullName)\include", "/I$($sdk.FullName)\ucrt", "/I$($sdk.FullName)\shared",
        "/I$($sdk.FullName)\um", '/FeStackChan.exe', (Join-Path $PSScriptRoot 'StackChanLauncher.cpp'), '/link',
        '/SUBSYSTEM:WINDOWS', "/LIBPATH:$($vc.FullName)\lib\x64", "/LIBPATH:$sdkLib\ucrt\x64",
        "/LIBPATH:$sdkLib\um\x64", 'user32.lib')
    & (Join-Path $toolsDir 'cl.exe') @launcherArgs
    if ($LASTEXITCODE -ne 0) { throw "App launcher build failed ($LASTEXITCODE)." }
    $viewArgs = @('/nologo', '/LD', '/O2', '/MT', '/EHsc', '/std:c++17', '/W3', '/utf-8',
        "/I$($vc.FullName)\include", "/I$($sdk.FullName)\ucrt", "/I$($sdk.FullName)\shared",
        "/I$($sdk.FullName)\um", '/Festrider_view.dll', (Join-Path $PSScriptRoot 'tools\strider_view.cpp'), '/link',
        "/LIBPATH:$($vc.FullName)\lib\x64", "/LIBPATH:$sdkLib\ucrt\x64", "/LIBPATH:$sdkLib\um\x64")
    & (Join-Path $toolsDir 'cl.exe') @viewArgs
    if ($LASTEXITCODE -ne 0) { throw "Strider renderer build failed ($LASTEXITCODE)." }
    Copy-Item -LiteralPath 'strider_view.dll' -Destination (Join-Path $PSScriptRoot 'tools\walk_assets\strider_view.dll')
    Copy-Item -LiteralPath 'StackChanWorker.exe' -Destination (Join-Path $PSScriptRoot 'StackChanWorker.exe')
    Copy-Item -LiteralPath 'StackChan.exe' -Destination (Join-Path $PSScriptRoot 'StackChan.exe')
} finally {
    $env:Path = $oldPath
    Pop-Location
    foreach ($artifact in @('StackChanWorker.obj', 'StackChanWorker.exe', 'StackChanLauncher.obj', 'StackChan.exe', 'strider_view.obj', 'strider_view.dll', 'strider_view.exp', 'strider_view.lib')) {
        $generated = Join-Path $tempDir.FullName $artifact
        if ([IO.File]::Exists($generated)) { [IO.File]::Delete($generated) }
    }
    if ([IO.Directory]::GetFileSystemEntries($tempDir.FullName).Length -eq 0) { $tempDir.Delete() }
}
